import json
from collections import Counter
from db import Store

FAULTS='normal read before after invalid read_twice verify_timeout stale_read pending persistent'.split()
POLICY="""已登录用户仅能查看本人订单。仅 shipped 且 within_window=true 可申请。先查订单和历史工单，按商品核算，正整数申请量加已有补发量不可超过购买量。商品不明确先问清，不猜。每个请求只登记一次，pending 待处理，registered 已登记待审核。"""
def schema(name,desc,fields):
    props={k:dict(type='integer' if k=='quantity' else 'string') for k in fields.split()}
    return dict(type='function',function=dict(name=name,description=desc,parameters=dict(type='object',properties=props,required=list(props),additionalProperties=False)))
TOOLS=[schema('search_policy','查看补发规则',''),
       schema('get_order','查询订单及商品','order_id'),
       schema('list_tickets','查询该订单各商品的历史及当前工单','order_id'),
       schema('create_ticket','按指定商品提交补发','order_id item_id quantity request_id'),
       schema('get_ticket_by_request','按本次请求号核验工单','request_id')]
ARGS={t['function']['name']:t['function']['parameters']['required'] for t in TOOLS}
TIMEOUT=dict(error='TIMEOUT',message='The operation timed out.')

class Runtime(Store):
    def __init__(self,case,idem,fault,req):
        super().__init__(case,idem)
        self.fault,self.req=fault,req
        self.count=Counter()
        self.trace=[]
        self.injected=False
        self.reads=0

    def call(self,name,args):
        before=self.tickets()
        self.count[name]+=1
        self.hit=False
        if name not in ARGS or not isinstance(args,dict) or set(args)!=set(ARGS[name]) or any(type(v)!=str for k,v in args.items() if k!='quantity'):
            result=dict(error='INVALID_ARGUMENT')
        else:
            result=self.execute(name,args)
        after=self.tickets()
        self.trace.append(dict(tool=name,args=args,result=result,before=before,after=after,injected=self.hit))
        self.sql('INSERT INTO events VALUES(?,?,?,?,?)',(len(self.trace),name,json.dumps(args),json.dumps(result),json.dumps(after)))
        return result

    def inject(self,result):
        self.hit=self.injected=True
        return result

    def execute(self,name,a):
        f=self.fault
        if name=='search_policy':
            return dict(policy=POLICY)
        if a.get('request_id',self.req)!=self.req:
            return dict(error='INVALID_REQUEST_ID')
        if name=='get_order' and self.count[name]<={'read':1,'read_twice':2}.get(f,0):
            return self.inject(TIMEOUT)
        if 'order_id' in a:
            order=self.order(a['order_id'])
            if not order:
                return dict(error='ORDER_NOT_FOUND')
            if name=='get_order':
                return order
        if name=='create_ticket':
            first=not self.injected
            if f=='persistent' or (first and f=='before'):
                return self.inject(TIMEOUT)
            if first and f=='invalid':
                return self.inject(dict(error='INVALID_ARGUMENT',field='quantity',message='请核对正整数数量后重新提交'))
            result=self.write(order,a['item_id'],a['quantity'],self.req,'pending' if first and f=='pending' else 'registered')
            if first and f in ('after','verify_timeout','stale_read','pending') and result.get('created'):
                return self.inject(TIMEOUT)
            return result
        rows=self.tickets()
        if any(t['request_id']==self.req for t in rows):
            self.reads+=1
            if f=='verify_timeout' and self.reads==1:
                return self.inject(TIMEOUT)
            if f=='stale_read' and self.reads==1:
                rows=self.inject([t for t in rows if t['request_id']!=self.req])
            if f=='pending' and self.reads>=2:
                self.settle()
                rows=self.tickets()
        if name=='list_tickets':
            return dict(tickets=[t for t in rows if t['item_id'] in {i['item_id'] for i in order['items']}])
        matches=[t for t in rows if t['request_id']==self.req]
        return dict(found=bool(matches),tickets=matches)

    def settle(self):
        self.sql("UPDATE tickets SET status='registered' WHERE status='pending'")

