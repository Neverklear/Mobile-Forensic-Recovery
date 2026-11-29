"""Optional operator-supplied annotations; never changes acquired records."""
import csv
import hashlib
import io

def load_labels(path):
    with open(path,"rb") as f:
        data=f.read(2*1024*1024+1)
    if len(data)>2*1024*1024:
        raise ValueError("Contact CSV exceeds size limit")
    rows=csv.reader(io.StringIO(data.decode("utf-8-sig"),newline=""),strict=True)
    if next(rows,None)!=["address","name"]:
        raise ValueError("Expected address,name header")
    labels={}
    for row in rows:
        if len(row)!=2 or not all(row) or any(len(x)>512 or "\x00" in x for x in row):
            raise ValueError("Invalid contact label row")
        address,name=row
        if address in labels or address=="insert-address-token":
            raise ValueError("Duplicate or invalid contact address")
        labels[address]=name
        if len(labels)>20000:
            raise ValueError("Too many contact labels")
    return labels,hashlib.sha256(data).hexdigest()

def annotations(record,labels=None):
    if not labels:return ""
    raw=[record.get("address")] if "address" in record else [a.get("address") for a in record.get("_addresses",[]) if isinstance(a,dict)]
    matched=[]
    for address in raw:
        if isinstance(address,str) and address!="insert-address-token" and address in labels and address not in matched:
            matched.append(address)
    return "; ".join(f"{a}: {labels[a]}" for a in matched)
