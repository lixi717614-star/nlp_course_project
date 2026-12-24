import sqlite3

class Store:
    def __init__(self, case, idem):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.sql = self.db.execute
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE orders(oid TEXT PRIMARY KEY, owner TEXT, status TEXT, eligible INTEGER);
        CREATE TABLE items(item TEXT PRIMARY KEY, oid TEXT REFERENCES orders, name TEXT, qty INTEGER CHECK(qty>0));
        CREATE TABLE tickets(id INTEGER PRIMARY KEY, item TEXT REFERENCES items, qty INTEGER CHECK(qty>0), req TEXT NOT NULL, status TEXT);
        CREATE TABLE events(step INTEGER PRIMARY KEY, tool TEXT, args TEXT, result TEXT, snapshot TEXT);
        """)
        if idem:
            self.sql('CREATE UNIQUE INDEX idem ON tickets(req)')
        for o in case['orders']:
            self.sql('INSERT INTO orders VALUES(?,?,?,?)',(o['order_id'],o['user_id'],o['status'],o['within_window']))
            for i,(name,n) in enumerate(o.get('items',[(o['product_name'],o['quantity'])]),1):
                self.sql('INSERT INTO items VALUES(?,?,?,?)',(f"{o['order_id']}-{i}",o['order_id'],name,n))
        self.owner=case.get('actor',case['orders'][0]['user_id'])
        if case.get('history'):
            self.sql("INSERT INTO tickets(item,qty,req,status) VALUES(?,?,'OLD','completed')",(case['orders'][0]['order_id']+'-1',case['history']))
        self.db.commit()

    def tickets(self):
        return [dict(r) for r in self.sql("""SELECT printf('TK-%03d',id) ticket_id,item item_id,t.qty quantity,req request_id,t.status
          FROM tickets t JOIN items USING(item) JOIN orders USING(oid) WHERE owner=? ORDER BY id""",(self.owner,))]

    def order(self,oid):
        row=self.sql('SELECT * FROM orders WHERE oid=? AND owner=?',(oid,self.owner)).fetchone()
        if not row:
            return None
        items=[dict(r) for r in self.sql("SELECT item item_id,name,qty quantity FROM items WHERE oid=?",(oid,))]
        return dict(order_id=oid,status=row['status'],within_window=bool(row['eligible']),items=items)

    def write(self,order,item,n,req,status):
        with self.db:
            if order['status']!='shipped' or not order['within_window']:
                return dict(error='NOT_ELIGIBLE')
            limit=next((i['quantity'] for i in order['items'] if i['item_id']==item),0)
            if not limit or type(n)!=int or n<=0:
                return dict(error='INVALID_ARGUMENT')
            old=self.tickets()
            if any(t['request_id']==req and (t['item_id'],t['quantity'])!=(item,n) for t in old):
                return dict(error='IDEMPOTENCY_CONFLICT')
            # Historical entitlement is checked independently from same-request retries.
            if n+sum(t['quantity'] for t in old if t['item_id']==item and t['request_id']!=req)>limit:
                return dict(error='QUANTITY_EXCEEDED')
            cur=self.sql('INSERT OR IGNORE INTO tickets(item,qty,req,status) VALUES(?,?,?,?)',(item,n,req,status))
            return dict(created=bool(cur.rowcount),**[t for t in self.tickets() if t['request_id']==req][-1])


