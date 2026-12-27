"""Cartuchos sorteados (sem nada do PICO-8 dentro) para achar queda no FAKE-08: chamam as funcoes com argumentos fora do normal.
python3 sorteio.py PASTA DE ATE     -> PASTA/aN.p8; rodar cada um com a "prova" (prova_android.cpp) compilada com -fsanitize=address.
python3 sorteio.py PASTA save       -> PASTA/save.p8: escreve ABERTO 0, 1, 2... a cada "PASTA=pasta_dos_saves prova roda" (o save voltou)."""
import random, sys
PASTA = sys.argv[1]
API = """spr:nnnFFbb sspr:nnnnnnnnbb map:nnnnnnn mget:nn mset:nnn sget:nn sset:nnn pget:nn pset:nnn line:nnnnn rect:nnnnn rectfill:nnnnn circ:nnnn circfill:nnnn oval:nnnnn ovalfill:nnnnn
tline:nnnnFFFFn print:snnn cursor:nnn color:n camera:nn clip:nnnn pal:nnn palt:nb fillp:F cls:n fget:nn fset:nnb sfx:nnnn music:nnn poke:annn poke2:aF poke4:aF peek:an peek2:a peek4:a memcpy:aan memset:ann
reload:aan cstore:aan dget:n dset:nF stat:n btn:nn btnp:nn rnd:F srand:F sub:snn chr:nnn ord:snn split:ss tostr:F tonum:s sin:F cos:F atan2:FF sqrt:F abs:F flr:F ceil:F shl:Fn shr:Fn lshr:Fn rotl:Fn rotr:Fn band:FF bor:FF bxor:FF bnot:F mid:FFF min:FF max:FF sgn:F time: rrect:nnnnnn rrectfill:nnnnnn serial:nan""".split()
def cart(seed):
    r = random.Random(seed); usa = r.sample(API, 14); corpo = ""
    for a in usa:
        nome, t = a.split(":"); corpo += " if(%s) for i=1,3 do coresume(cocreate(function() %s(%s) end)) end\n" % (nome, nome, ",".join({"n": "n()", "F": "f()", "b": "rnd(2)<1", "s": "s()", "a": "a()"}[c] for c in t))
    return """pico-8 cartridge // http://www.pico-8.com
version 41
__lua__
srand(%d)
function n() local k=rnd(10) if k<6 then return flr(rnd(140))-8 elseif k<8 then return flr(rnd(600))-300 elseif k<9 then return flr(rnd(65535)) else return ({0,-1,32767,-32768,127,128,255,256})[1+flr(rnd(8))] end end
function f() local k=rnd(4) if k<2 then return rnd(20)-10 elseif k<3 then return rnd(65535) else return n() end end
function a() local k=rnd(5) if k<3 then return flr(rnd(0x8000)) elseif k<4 then return flr(rnd(65535)) else return ({0,0x2fff,0x5fff,0x5f00,0x7fff,0x8000,0xffff,0x3200,0x42ff})[1+flr(rnd(9))] end end
function s() local k=rnd(4) if k<1 then return "" elseif k<2 then local o="" for i=1,rnd(30) do o..=chr(flr(rnd(256))) end return o elseif k<3 then return "\\^w\\^t\\^i\\#3oi\\^c5\\+aa\\-b\\|c" else return "abc,1,2,"..rnd(99) end end
cartdata("pc_fz_%d")
function _update60()
%s end
function _draw() if(rnd(9)<1) cls() pal() camera() clip()
%s poke(0x5f2c,0) end
__gfx__
0123456789abcdef
""" % (seed, seed, corpo, corpo)
SAVE = """pico-8 cartridge // http://www.pico-8.com
version 41
__lua__
cartdata("pc_prova_save")
n=dget(0) printh("ABERTO "..n) dset(0,n+1) dset(63,-1.5)
function _draw() cls(n) end
"""
if sys.argv[2] == "save": open(PASTA + "/save.p8", "w").write(SAVE); sys.exit()
for s in range(int(sys.argv[2]), int(sys.argv[3])): open(PASTA + '/a%d.p8' % s, 'w').write(cart(s))
