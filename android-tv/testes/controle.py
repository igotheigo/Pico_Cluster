# gera o roteiro de um controle USB de mentira para o comando "hid" do Android
import json,sys
D=[0x05,1,0x09,5,0xa1,1, 0x05,9,0x19,1,0x29,16,0x15,0,0x25,1,0x75,1,0x95,16,0x81,2, 0x05,1,0x09,0x39,0x15,0,0x25,7,0x35,0,0x46,0x3b,1,0x65,0x14,0x75,4,0x95,1,0x81,0x42,0x65,0,0x45,0,0x75,4,0x95,1,0x81,3, 0x15,0,0x26,255,0,0x09,0x30,0x09,0x31,0x09,0x32,0x09,0x35,0x75,8,0x95,4,0x81,2, 0xc0]
B=dict(A=0,B=1,X=3,Y=4,L1=6,R1=7,L2=8,R2=9,SELECT=10,START=11,MODE=12)
H=dict(CIMA=0,DIR=2,BAIXO=4,ESQ=6)
o=[{"id":1,"command":"register","name":sys.argv[1],"vid":0x1234,"pid":0x5678,"bus":"usb","descriptor":D},{"id":1,"command":"delay","duration":4000}]
def rel(b,h,x=128,y=128): m=sum(1<<B[i] for i in b); o.append({"id":1,"command":"report","report":[m&255,m>>8,h&15,x,y,128,128]})
rel([],8)
for p in sys.argv[2:]:
    if p.startswith('+'): o.append({"id":1,"command":"delay","duration":int(p[1:])}); continue
    if p.startswith('eixo:'): x,y=map(int,p[5:].split(',')); rel([],8,x,y); o.append({"id":1,"command":"delay","duration":700}); rel([],8); o.append({"id":1,"command":"delay","duration":500}); continue
    ps=p.split('+'); rel([i for i in ps if i in B],next((H[i] for i in ps if i in H),8)); o.append({"id":1,"command":"delay","duration":700}); rel([],8); o.append({"id":1,"command":"delay","duration":700})
print('\n'.join(map(json.dumps,o)))

