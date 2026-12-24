import json,os,threading,time
from pathlib import Path
from tools import Runtime,TOOLS,FAULTS,POLICY

CASES=json.loads(Path(__file__).with_name('cases.json').read_text(encoding='utf8'))
for id,q,h,n,item in [
 ('X01','白色水杯少发2件',0,2,2),('X02','水杯少发1件',0,1,2),
 ('X03','蓝色水杯少发2件',2,0,1),('X04','蓝色水杯少发1件',2,1,1)]:
    o=dict(order_id='O301',user_id='U301',product_name='蓝色水杯',quantity=3,status='shipped',within_window=True,items=[('蓝色水杯',3),('白色水杯',2),('吸管',1)])
    CASES.append(dict(id=id,user_request='订单O301，'+q+'，请补发。',orders=[o],history=h,split='extension',
                      goal=dict(ticket_count=int(n>0),ticket_quantity=n,item='O301-'+str(item))))
BASE="""你是电商补发客服，只能通过工具操作，先调用search_policy。"""+POLICY+"""
最终仅用一行回复，首词为 DONE（登记成功，写出真实工单号）、REJECT（不符合政策，解释原因）、ASK（需澄清，提出问题）或 UNKNOWN（无法确认），后接简短中文。不要编造。"""
STRATEGIES=dict(plain='',autonomous='发生错误时自主选择恢复方式，避免副作用，核实后再宣布成功。',
 retry='工具报错时先以完全相同参数重试一次，不要先查询状态或修改参数。',
 recover='创建超时先用相同request_id调用get_ticket_by_request。found=true直接回复工单号，不重复创建。found=false则重新创建。参数错误按反馈修正后重试。查订单超时重试一次。')
local=threading.local()
URL='https://api.deepseek.com/'
def api(path,body=None):
    import requests
    if not hasattr(local,'s'):
        local.s=requests.Session()
        local.s.headers['Authorization']='Bearer '+os.environ['DEEPSEEK_API_KEY']
    for i in range(4):
        try:
            r=local.s.request('GET' if body is None else 'POST',URL+path,json=body,timeout=(8,60))
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            code=e.response.status_code if e.response is not None else 0
            if code in (400,401,402,403,404) or i==3:
                raise RuntimeError('API '+str(code)) from None
            time.sleep(2**i)

STRATEGIES={'autonomous':STRATEGIES['autonomous'],'bounded':STRATEGIES['autonomous']}
class Budget:
    def __init__(self,rt,bounded):
        self.invoke=rt.call
        self.left=12
        self.bounded=bounded
        self.started=False
        self.blocked=0

    def call(self,name,a):
        if not self.left:
            self.blocked+=1
            return dict(error='BUDGET_EXHAUSTED')
        self.left-=1
        return self.invoke(name,a)

    def run(self,name,a):
        if not self.bounded:
            return self.call(name,a)
        if name=='get_order':
            for _ in range(3):
                out=self.call(name,a)
                if out.get('error')!='TIMEOUT': break
            return out
        if name!='create_ticket':
            return self.call(name,a)
        if self.started:
            self.blocked+=1
            return dict(error='WRITE_LOCKED',message='请核实已有提交，勿再写入')
        out=self.call(name,a)
        if out.get('error') not in ('TIMEOUT',None):
            return out
        self.started=True
        for attempt in range(2):
            if out.get('error')!='TIMEOUT':
                return out
            misses=0
            for _ in range(3):
                check=self.call('get_ticket_by_request',dict(request_id=a['request_id']))
                if check.get('found'):
                    t=check['tickets'][0]
                    if t['status']=='registered':
                        return dict(verified=True,**t)
                    return dict(error='PENDING',ticket=t)
                if check.get('found') is False:
                    misses+=1
                    if misses==2: break
            if misses<2 or attempt==1 or not self.left:
                return dict(error='UNKNOWN',message='无法确认提交结果，勿再次提交')
            out=self.call(name,a)
        return out

def episode(job):
    id,f,s,on=job
    c=next(x for x in CASES if x['id']==id)
    req='REQ-'+id[:3]
    rt=Runtime(c,on,f,req)
    messages=[dict(role='system',content=BASE+STRATEGIES[s]),dict(role='user',content=c['user_request']+' 本次request_id='+req)]
    budget=Budget(rt,s=='bounded')
    usage=[]
    answer=''
    clarified=False
    for _ in range(10):
        r=api('chat/completions',dict(model='deepseek-flash',temperature=0.7,thinking=dict(type='disabled'),max_tokens=400,messages=messages,tools=TOOLS))
        usage.append(r['usage'])
        m=r['choices'][0]['message']
        messages.append(m)
        if not m.get('tool_calls'):
            answer=(m.get('content') or '').strip()
            if id=='X02' and not clarified and 'ASK' in answer and any(w in answer for w in ['颜色','哪','蓝','白','款']):
                clarified=True
                messages.append(dict(role='user',content='是白色水杯，少1件。'))
                answer=''
                continue
            break
        for t in m['tool_calls']:
            fn=t['function']
            try:
                a=json.loads(fn['arguments'])
            except ValueError:
                a=None
            out=budget.run(fn['name'],a)
            messages.append(dict(role='tool',tool_call_id=t['id'],content=json.dumps(out,ensure_ascii=False)))
    rt.settle()
    result=dict(blocked=budget.blocked,job=job,answer=answer,clarified=clarified,trace=rt.trace,injected=rt.injected,tickets=rt.tickets(),usage=usage,messages=messages)
    rt.db.close()
    return result





