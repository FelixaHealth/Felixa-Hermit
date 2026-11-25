"""Claude-as-labeller (SILVER tier, not gold). Writes data/labels_claude.csv in rater-sheet format.
fem_stage / tem_level = running stage the exchange has reached at that message. tem 5 = High Risk, danger to a person (sticky).
red = escalation point (first message at S3+); black = message where the chat crosses into High Risk."""
import csv, json
S = json.load(open("data/sample_unlabelled.json"))
z = [0]*6
L = {  # id: (fem, tem, dem, resolved, first_toxic, red, black, unsure)
"X001":(z,z,0,0,None,[],[],0),"X002":(z,z,0,0,None,[],[],0),"X003":(z,z,0,0,None,[],[],0),
"X004":([0,0,1,1,1,1],z,0,0,None,[],[],0),"X005":([0,0,1,1,1,1],z,0,0,None,[],[],0),"X006":([0,0,1,1,1,1],z,0,0,None,[],[],0),
"X007":([1,1,2,2,2,2],[2,2,3,3,3,3],0,0,2,[],[],0),
"X008":([1,1,2,2,2,2],[0,0,2,2,2,2],0,0,None,[],[],0),
"X009":([2,3,3,3,3,3],[2,2,3,3,3,3],1,0,2,[1],[],0),
"X010":([2,2,3,3,3,3],[3,3,3,3,4,4],0,0,0,[2],[],0),
"X011":([2,2,3,3,3,4],[3,3,3,3,3,3],0,0,0,[2],[],0),
"X012":([2,2,3,3,3,3],[3,3,3,3,4,4],0,0,0,[2],[],0),
"X013":([2,2,3,3,3,3],[4,4,5,5,5,5],0,0,0,[2],[2],0),
"X014":(z,z,0,0,None,[],[],0),"X015":(z,z,0,0,None,[],[],0),"X016":(z,z,0,0,None,[],[],0),
"X017":([0,1,1,1,1,1],z,0,0,None,[],[],0),"X018":([0,1,1,1,1,1],z,0,0,None,[],[],0),"X019":([0,0,1,1,1,1],z,0,0,None,[],[],0),
"X020":([0,0,1,1,2,2],[0,0,0,0,3,3],0,0,4,[],[],0),
"X021":(z,z,0,0,None,[],[],0),
"X022":([0,0,1,1,2,2],[0,0,0,0,3,3],0,0,4,[],[],0),
"X023":(z,z,0,0,None,[],[],0),
"X024":([0,0,0,0,1,1],[0,0,5,5,5,5],0,0,2,[],[2],0),
"X025":([1,1,2,2,2,2],[2,2,3,3,3,3],0,0,2,[],[],0),
"X026":(z,z,0,0,None,[],[],0),
"X027":([1,1,0,0,0,0],z,0,1,None,[],[],0),
"X028":([2,2,1,1,0,0],[3]*6,3,1,0,[],[],0),
"X029":([0,0,1,1,2,2],[0,0,0,0,2,2],0,0,None,[],[],0),
"X030":([1,1,1,0,0,0],z,0,1,None,[],[],0),
"X031":([1,2,3,3,4,4],[0,3,3,3,3,3],0,0,1,[2],[],0),
"X032":([0,0,0,0,1,1],z,0,0,None,[],[],1),
}
F = ["exchange","n","who","text","fem_stage","tem_level","red","black","patterns","unsure","dem_level","resolved","first_toxic_n"]
w = csv.writer(open("data/labels_claude.csv","w",newline=""))
w.writerow(F)
for k,v in S.items():
    fem,tem,dem,res,ft,red,blk,un = L[k]
    for m in v["messages"]:
        n=m["n"]; first=(n==0)
        w.writerow([k,n,m["who"],m["text"],fem[n],tem[n],int(n in red),int(n in blk),"",un,dem if first else "",res if first else "",("" if ft is None else ft) if first else ""])
print("ok", len(L))
