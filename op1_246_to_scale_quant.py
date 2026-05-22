#!/usr/bin/env python3
"""Patch OP-1 firmware #246 into the scale quantized build.

Usage:
    python3 op1_246_to_scale_quant.py [input.op1] [output.op1]

Defaults:
    input:  op1_246.op1
    output: op1_246_scale_quant.op1
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import lzma
from pathlib import Path
import struct
import sys
import zlib


SOURCE_NAME = 'op1_246.op1'
TARGET_NAME = 'op1_246_scale_quant.op1'
SOURCE_SHA256 = 'c5315218f825f143b415ca554516541898abee843d3a236df0b54c04e1fb13a9'
SOURCE_RAW_SHA256 = 'ee96790ae90e4bb1e21174f08b6d1c0e4c222b7075c1806ddd7221b4059e8171'
TARGET_SHA256 = 'b00e1025cf521175d2a3d1bcb9850a04c9c5d0a25c378ace5a1f3a809b29a836'
TARGET_RAW_SHA256 = '75fab6767b287149323074fef92ac42ee124effd545d9fdf770b485f5e3a0e93'
PATCH_ZLIB_SHA256 = 'e7bd11e59942b0dadd2659b3a1b6c059ea34a45ed8c137f6e388b011c7ef242c'
PATCH_B85 = """
c-qxF3vgW3b@%S-^WJK0KUpSzHY7Z+`4}Uw-e<o?##&3ZB}K#{=A#e>KOxDMsD8-8u?e17#!Vecip1g+*`$>NcxY-
S4&jq#Z0a_oLnz5G4M{0Us9!c@XeOm3q^-dY+jBqfvu{_j{L4&tX0`X6bMHC#eC|2--uJZe#&!*LJd6?fyvTm(pZlX77
%hTEEUp_!iy4NVR1>OZAXSUSR1GN@9cjlsr0*Q~-m`VIb3{>4rhA}o5KDl$iLfeYw35zs@U36HeV||2)-
$rTZ)k8;M2o5srDw2fsJm})%c{sdqnlTxBCD?t)h}7GLRsH4h}BPQ#J7>b<?sb`(*`^as5|W0hVXj;?j&G<fFd5gd?Ow
pa4j9NMd|Ba6@e*^_H{+B4~g|#;E%}Bqnk8C+eFZ!7{Vysfo~-
v4frNv(Uhh|lpWftNGu&q8}W#;U56PblTlsMfuK8tIzNL|@J(t_JyB{r$3r`jjwX`{HoU%$O>B6me@A~GR*eqaPgn)1R
wAAP#2`Uj%@ACJo=sXR%{Aa-
2YZywef|BbB7?Z0_9mP`+!4b=eS@Q0VFs~eG#yLSQt5F;GtyC2b3npKv~g_WiammZ(4ko66tNo}#dMCRqp7&9b1V@}$7
4)sPVg#?&3FeMC0weQa-tU3qG>ILPXM9C<J{x#_ux(fM~I73F+S^UD>UF5>oub3q(R1a>CvPSuf<0a9e7Q#)jBt6YV6E
b8}?dF1-~cbj@4XHPjRDZM5yK%O*5iN-EhHlR7<A$01rgC`7PRk_?k&OF_h4wDMRD-)RIvxZ3ht}6a<kQ-D*K}-
(p918lpRCl!#8MR&3hn{!_w0<hG>3@Hn8i6Lcl_9oQaAD?9M*-
tZj;#1L7tC!n#FP{O=>BP<A2Pt{`cx(?jt9diT_#06-
c%~`EAAi`p`AVIC~z+GNG8?|IAs;db+1(Zg27@H<v_ITF^J#5%QlHl}Pz>;xa*d*}qDjqeL6h)1}?1`mq8}VmJ7qTWHC
8Ug6BN;Vfy2613#AAX5M#=z}Cu@l)B^3kvrg$5iZ^Z1bHpIAiB7(4}_XH^3)v%FGFA3l6;K3vWzZPTOG}Ne(PBL$%lF?
+G`I4iZD8bU|4*WU7M6j2f8js>}z}{&mcAAblM|-LA7&UaTr8n30b23(|*2bcE7-
)A9+JXXu?bxJietUJ3=u=^3aD&+GR5X^>nZ45SXd;!W)d8g$u+r3MB9^v$I3O83D=Xc=t;E<eD>2^8N)DcwiCVwZVj_t
)<xz%4_st{==~2j(+-+JMe66Q#kmUuAqchf6_u0?>IzD^Og-
<^jjp=qWNNB*3&z}?A`QwIs5AL>I6N8MU>yV2R+fuN$sTc8kjUB9D@*Hb6b$ILR@g}}theOQo2^gyCzHqmrmWrm5*&k-
SEwu8|SmH@`Xs{=uY#kjL`jehjk)=)Rn$qjm*@zXN>+2rvC7XkILUWMBI$fQ^P|NSWr*i~G1K%59IjJeFR#UZTQq`0;2
PRRK1{f+5)Pa-^d6a>vgyw)G3leA8y(t{GxiM8P#-!u0()C&*Els2v;J+9LFPczIH%Q8NO-
1Sx)cIlrwN46PK7zp)Z(>|*8Y+G&#>A?zB!@4W*fbPihy)NqeLx{%ikP9p98|KMh}npX7YQmAlS)O^bV_NoK~kKP3Y4=
1WJYTKgp!Oyc-TN2Kq|xx2OE=m)bMmwqnesxY+Q)RXyYIxy;M?zksO3|0?C!~N$`-
+6)wdF+t?gzu#r#DhWYF{D;uJ6E}8-3ak}2qiD(kMXhUQV16HxYG~~pX5>G_qaW;EcZc02AHBvDLY=gWU*9-
@4g#Eu^xZM+=hnBK=*$@-dW`l7UV!%)iLR_cf3TFi29D^#)#c-&N&w_)EWR3|N;?pPl0yXJCP&g8frjSVzn(k-
{8;w}PP#6~o?WFGL$st=!4%%9BkWZYmu^}eIRx*_U_ofTHau;loS4HmZ+1Arf96h6_*R3-
$@up%=$I@ranR;5U)r=Tym?4pKP=gqUskVX15+u2CxG_yqSKNU~iHE#T_RVTK=7MCE$Ducep)|%*Da9VF!(d%kY~CDnW
Hb0op?$6jgG-Hgl4_8SfyN1Nsvfi9izPLo0(Xy427=L3<oH(P^O2!@2D>lTTp%^+hQ|U9495}@%8-
p>I`IqapVOrF!^Tkc&>i@qTFgHS8|F5<NK#3Gij!OnVo1o60;cO)F$~JnT5k8J@Wq;yEfiKp!XTwwO+jAPZ3GeP-
4%9^MhX$b{hd1ohPr#)-6B3dcQe~+)AO3fH=2dVHmq#qC&&5h#OItobh=@84<F?GqQ^mzINO2SZTIk@L-
LHlR)8Nqbl6-QNzLxzfNcBD_SvCn_wK9s-
kmcoK6<!>!m|fIvkv3qH}PY$dUFRJ@f^%H>af*MkOGB|0BJ2Dg_!pIJ_Dm$_@Qhy8=}Vy$o<a7U61Rqw{eatqTf5iLnE
V|13iPILlJU}xN#%iXkX&#Iw>1kExjW%;8aeI&8Zcz`_SPun2x7ckiRL`2K%eG^0PX--U-
?E!c#zafDo3_yE^ZQVOwW^@u2~?cXZ&pJ%`Y)6;yPsx*~>O>);0!W(V<JYRV99|4awY+IL3204yN|qxIZ<adKRRuqK8x
Xh9%XS4`a))mHPUo3z!1Bh{|kxVOTE3io03*$({YgmRTPR5xwc*KFFvZ={OiiA-oc8AEP0AiKpA{1i)59c)ioEIAZ%D5
O)>rwLGpA-O;x8A0XeN?Oy>c5ng^rzcL`r8v=vrIVfb?+6oezuPr5I0~Us*WI_3EaEyW-
O+*3x970yg{@tk{XNmG+pzMRTX7Q^(}3KM3g@pxB7s!)@%`$CZm7OnXd@9<&-
E4>qfcza?_)m7iS)?zb3z!s*MoOoRf*7IVw-qew*|-
aWHL!63cI9pzWyeSiuM<uMrbNeZSeUeK$QpZ$U=z)bS$^&<JipSp8dlw>Y7bFUbho}r;LoEv{Q>k6Sv29;;#jf-
T&%E`P{(|H}`Kpe6$>+)K2^ikrJh}_4N^}0o~GGsm5}ddc|r+>uCGB`lVJIx`Vdk^<?am<@iMNPMkVbj*v`3BKPa-
=c<+Jk{&I0<!aK(KucMT)u#LLdt~kk?R6*)Qr|(S9f{V7gDuuno+MbijT_e9kDs!yn6%vP`Y(bk{2pNMc~(T|2}1fhm?
IeI=-{yc%>Ga=SP`SydJLN=r3zL`YPNRe@dOSB<w`ZKY(LztV(a-IWUT!-BrKCr?pMn`=n{mhBt}{HJw}-
)V{7g!tUXtDN6e9tDJg>0_Pu6+=R#}2E2JeVm1>!Sa=*D6!{4J<Z$EsDDd)HnJ&vaT<Z(Wb50>T2^A(kOAur}bRrzp!j
zbTWl~;<8{{q4CN+HDI5QE7tcJLLnAHWp?rwdi+Y(Dt-7lVi{vp<74&-
2f0NAG!i0V)eu%1hLUIUxq6E3AcRUbkpHzq!RafN!Kedb|A4kYM%xl-
P}UDVhD0S_Zy)VxZaj3Sb1w3^ZH8fQdHuKUoe=r$OTSI9FaVBwD-
5TcD3HQEBZdUk@!5uG0m%VxUspe)w@7Sb`~JArN5>g7sEE<1Si=j_f;{RM&NXrdK<Ldw+X0+&g+K*!!(x?;opxC@?EB&
?8_9)@A$Hs5*6RPn!1~Jx2PKL%-poeib@82y?@9ZU@RKG{&I{(DA-USif>l8|7XJAj=dQNH1%_wawPo2`8^6#hC%!Yn$
W0%a`eghH$t{7Q>6=s1nlGstw((`&K@;LCtgv){A^<D6GgU|3-
kx5#t69pxnB^Le{&dRBw^?9&>uv1;}cD&L7s_Lg)P%uL_deL-
c0<SLidupYY#*;lHSi(SOL{SNZSlZ|=ulKDz|g?|;7aIKzh+JjH+Q&z-
;Bk4spz?L1VVMalz@?ilWwCY{r@b!&hXWLlV)vfm~SH*t6^hu7J^9KW8!>p7g^aE8NcrkUeF=Uqc1Ubt`22XBYXUw2>U
AcMPyMw~Xi!tEW|vBiV&_NDMpSHXbZ&XIwk!M-
kq3$hFO7H_^N4+d=a@2Lm|Y!|x0jlwA?ori`lkp(?uHJ7(SIKFZe!<rMGZMGgKE2X7Us)Y3<<(jQ0G07TEn0o5Mp&^u8
LTdtB0C>^~?#W6O<=RlCzUv?g3-WRJTMpF%SmnMzxgE2)aZa$pE1c|8;bx!B{bbD^E66?pt6f+FJ-*Z_SVz9YW-
NjpWc+^|MOMFW-TQdxE#C}%Q$n5QUNHc*N7;ZabPLHkLc4@A9_(wC9P92GnwjqZ2?>H&u=n7An$NwM7u0t^!wOlj4li!
D4uQ;N2lKgOfPcz|C%QlFU+{a&9IL(!oKwIVTfet5)|c^o@XBk?F&*FeCRorqU4(y%;>&(P@Bt6r&bqF2(oZhYZ@5H1m
G*;PFR)$&7b}6QFM(?)#=$l!ljoZoJC3L&QTQ6rcZE#!b}LDR)pT;5HI6GGmA?B7iOumWOQV44e)mWrhCuJ~YE)h#cAq
XUsCfJ{PZhf();N*`QI1$s<X5`ajHqd~T!}!1BP~yzMG<Qk^a)9f=B>e^b;#-EenNWdKD%-S!VR)8xf|-
Z&`lywfEcS#P&g=cm;vSF7U6)ZoNb0={Kq(d$>E<V;Gg3Bi`MX&KSetO6wXLw4LT)nveSG(49WpBaG<#EBkRF(vJ%}mv
}?MXCo<0X!o2{p4)d|YzOfYp?rx-bzJH)Qp{L%mcS0;ShUc-}4@6|Oy$|x_pc(YH*P~#mbJ$1{-
xp$S3KWNOnQ2$0!h5KmbyjM9quk}56<ca$qug9X*2M97uJ+D4EXYqR*U`HDmb)3!s0HlNYt^~H>#?6R8=qBNaf^EGxz@
=SUb}(k!t-
Q1&d_8&_x;m?N_4Piy4J}@rN)gp<G$@1=h3~yj^$BYG+p9;V&37pjP+1S2jp}A`w{8UU82V@@9`_zW3;G;XzgK}*({;=
mZ0zD^upkM^6Zwfr~H#*%Vf@*@EiGurwWZ_OSgNvW_{^Yv00xx+d0wsu+4~Iz42zVHN_8^wx*S8$sIDnXJ8D4WC@w~jX
a4h)6*d1W;JLXM~&8z{9<8&90a{tdoHvU-
d+gp6TDq5e*zAnBwd%uWiR1|({=7a1m&(q^MINuppH3InOfxWvsf5@&j=E-_O>-
xZ{d7y@}r=V&wcb!NozEF841>d%tu+KIk7CqOoXgmaw|Ym7UlM#eC}~5$ZUq-=hs`n`ZrRp8T+<vCT1vi1F-
1zuvq>Rm&GRui!Yp!#T;O<%)=t^uapIh+9fwbzt%g%iRukltgM9bxp|0f+lsxxHg3g!VCig){rX|90c7lcvjq~@jitPh
8wUFC7~Qq+D|RV7G(=)`xw>4xYhNI|Kz8KMSlBBeU0$NvI!fnu8k$D_Sb_Y~h2JN?MACaE=oe?-
j__L#94M<0Jhvq{Xv6H*gmtSbxGkylj}!U0(1qkvJkQFD!p}e7a~(I!d0nu1P9yJv+rua4LfK)u`PjE`j3Mby`vq)%L7
QJ0=T~m?tKj@9ZGN`BD?~nDg3l!(5u~1Pu?|j?DB?hGn}NO%==Cp5Prn4{?VK)JzyDl|HJ%qIF)U*{sVp)@NNau?Tks;
Gl`H@m>>aO-hxCSSX~sh7at!GkRK}G)4oE>($dRk$U2n8le~CM1le%*2p#SZ^BMEeN{S{*8v*7<R=s*5joBuglZq`}15
x3$H@M#4;HIu<`n=HW=0`V<`BD>p(#h&d1*;<$!zr?e(xYV<?xJ156saAJ~m&!}wRJmWgT<S9S(*jo0bh-`-
H72(*^AFU}UJ~yWmKqCsjqzS1<HmUF+Y5>;xCUo%3-
(%~Mi$gD;787~6Tt6IbAs{<t#Qk#c;N1FZCoF(v<}xv=zKnFJkmpx0gx_HZI*!a2S7SG{SoQaO>WT+fpmSG^q5UNkac?
J4C_z_`p6m9>E;>M>3pDX<8)?AH^zvSB#w2Xi(=_2qPL1IbPr^{!!9Elz#+saf{Me{@)+!?i37rtYx+V~Ixthm1*`r?W
N%!mcDDwm*(|UvFRU)9#oCo8XZOt@rei1Zg)p(h6ofk@?}m7#CxT<p?*8{i>l@IHLi>snti8+=&6+2guZ8wYy#JNZ-oy
J}?yO106dctgXy<bkA56cwh6B~f={MK;+&d>{+FaX4hD^asIe~@C<PW>5g+=n17<T4FA~Gm{xMhxVn^~o}*ibjQ)d<J|
Gjzb_A!Kc5oOx9=aOsaQeiH$Z{y|p=r0=HE$9&RPQt4xk^o&RPBOdAMELVl?WpUzOvsw^j@A|KjF?haQ7U3^gR*_(nD4
S4=UUT>Eg#mW^nZ((~o?fV%n%$@ttkVyXm~MAZ9IMZR*}GpnXJ%tX%$@>fk6tKde|4Xa*;4AF7x%STUx6alfW2wOP9W;
Ir@SW$ojd(VM|=T~jrOZAZt@umhj|4M3MxQA!KSwgu!vtWfy0ayeZKO^f+glkCv4|%wxYDsTUfdS3iR;I&d<2`nGU-cK
cC{`&T)E|%_-
P4l+L}6{g)eBGd$kP(7i&(PO?|1=A!JqLp2p;SM^0^^#Qwfi_jhcL9}|85V5R$M(rALGica~1rXE>g3u%i3y|igs2<1^
vWu3403xC!C;|7%f;CJ})}r+U>oXxv2*Qsg!5ZcGr#$!{0De2iANJtC2l)Fq{)h*EOtMezqV=o?{~X}=aQwGD_@@ECm*
bCm@J|B%L5@G}!G9I-
;~f8z2fq*Sk8u3U9{iW3NkuTFY_ZnlKFzN&!TGf%IKQU!0^Fx1!TB{LIKOrT=huwj{8|y5Un3!_D?&D82F)wrcfMI=D)
775tT8Wx--vmsDZ}q_bE&xies%L&@?u4HrD>R9_+4XOXA1D!3ggS*_tP-meRgf%?FAtm?;an94JC_z=?wALGDGaOC^kg
4AB$yIb8qZj>G7#I_C79Mqp*h!50>!Vc#-esQ(II~-PV9jO6hjDqu20xZg0;`|NExVf6t8i-
&aEaJ^v5%uPe}huI#QFum1C-
OSzuAiu9bzb()nfGgOlEXwaJ76LeqPneOAfd32FJv*qviR5NycMJh$dPU@`*+i!T190o{T3~RRMj3qWiJol)lYDk9bxi
VSE2F&*rH<K>#QA6f06*s5KKI(k)$BG->m-(oR&3{tdm{5Gwi1~uzu7WFk)aB+=iko|v`KY=HRl&(BwLa=f^8v-
pFRG8a#{9hEX6BfW+G_SI`*<|_E#|E_3yk85BOApP=Q5+X;wVOO7P!JFt~kq#;)+vi6lYM?D6Tj$2e;kC=7(KaVKEf4$
~3l@z@2-
=g_5i)8$y;uaf04@8(WW|Y|D|oNB;RpRkz*0CL2;X%@Qc4%B;zfN^=ft7#(%bxoldZg=nx=O$5X1U{b+wqm1;%sj8OM(
*094;d<%2Q^9Z=PNubRVnt}bV8~eSfPQr{yU*Fs9?UBJtgU_0ZMUs=+p0#|wn{;(g7T8~?b?6<KfnLfmSFgU8fPwMRo3
1@9{pIe^;J0j^EdC@+kq8<*{n~|YBKmyGCW5LnW5|=_5KatZ5OQuim%EBx~j=V(T3eFZep=eA&0V6YCsKj1(a+52p*i}
rOg@gQ&?-
JmjnpnvDe^Fio%AxR!0M9;6%S@4O0z+CR=xcr1UT8uj*c7X2t)#bTd>8!Y^d*ZwOg08%)>sn{Zf^q+6scnQ6p2lHcEcw
L;qN*nhjU8CEXJ+M^Kc8~rjHO|mA)7~<>?Yb0155$o^se~k5ktRvFd)j0Gce1W{7P;c~mywT)XX1t^~MoM_&)oHvj<@3
f!fj3@tyy2I*)#nX`dgB{^ByXHHOU3%RR`s(PkKelnBa`%&XBa_y(Kje}VVWxo4~+GDnys(VD@n*$tNA@y_-hgzezSsl
vTIEz${nguCnWvGsgqr;0R1(ECII?0K#wxo;fbk?TK1B#ruv4HUAF=LL5|N-
yu7aFhJaZUs*uHrlU;WL{k|f4h|*ht?_EIeFQU(<^e+K@1n9RH(HB$t_kn&d(A$dW5hnlO$*$c%uP>r6XYzsm0MKiT=s
J@R^oN0dSrL6DlMnR$Ko3`_<K82bH|JmQ%_)7%z8W^C>tWfFSv^c=B{j{z!7vwxM0xK)l>0bxUhz1<=I-
{oj`n&PdJQ;lWkIj;Bpm!wDz^Ui>lthLs)xk2GKN~0vC#Doi5Y0$d~?RS8QQCOdmpsZyw7oH$7MG5*U;8@JGA;CaRu+A
K>Hd#HV*A8d7oBjFX4SmXn&mdxd+;d<PNgr;0s53B*9mPuL9p?@KxcPf^P$So8j9IU(%mwab-
)!dKk308o0eMkg+}svsw!6!JlTV=b?SMtsO|Y6xuBhXRIrry%5?DUy-p|pj`v)pFW?l2B1ApPMu*UXZu-
?{TDjy|13zdeF6@M?@-
UIRWYR48tEqRp<tb$xF(7dq0cWVoT2cQvO9*PZo4navaxnwl!fiS^#*@ML$H44w0^@|Hx<N7+6;x($j%6u-
F31v3ZNK7oM64i-
Up`Tz~KbR{7U5&puWxyaIis<9BL4DZXc7X%wX0Yjk3#>fCuvOxl}2fl?Jmaqp|+;^5XfH(fF1s3NJR2<NV)rF5c=qQ+a
;yd|&ftQPT|3@+!AD4le?KJj(r%&#gS|u6@CJ%)w8bc31l_w@0b_$Gg1ZNMJVNv#YJmN4_+R+G^00DV0cWpQq2y-
f+~bmc8LsEu(BccikyhNePK2_Jj>AQ68T5=+}Ltzi`Smg+2Opd-SaQ_`~zNL?J7_@PDN$J^w3pi8N3BM{`1~hP8q=kZF
l}^KJUU5cpGZU^o;UAkl4K+Sz<7RW`atD(F2K2#4qsCNEE6(&jKbwV#<@G522r$m4~8+^D#({E|o5<na~`2c<wbAxr9a
0izT3Xpay~rFC+5c)1)j)ARxHD_gp{Pu00^AKEYJ3#ztZ*#@EAm9_{Vsa?>4mrO83)tdHyp#3XV37zcnJXiTtV49~{WI
?$R7b%Fi2*eC|i0Hlo9RNLUGv_EDZmCjStosl#a6nKBW0D(r+NWtm{?7{Jzg|NAm`DCfNB)>2KT{<C^;yVo0O`|}ggs7
cuhTl=w0`Nd-YF^~!!z6@PyeRdfa)!SqFhN|Jbsz~lgb>WT!plb^0|lJDx`ScwWF_uvlqDcI7O;j^1h2JTCY9V0^>SS2
@Rdzy(N0vR@mHsY}$A0UY%LnE<e1q5bpNTyM6Q?AAPeQ_VwT5qi^xiJAL#{AN@|M8GYv7g*`VgrS>h=a$&`V0ObD<V*d
wXA>H?XiL(rr3nxFHTlCRc&fy~IUxAlDjZj(O#N|5>9{%t_yexweM)iMzQCS(v{~vCH<%j
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def read_stock_package(path: Path) -> tuple[bytes, bytes]:
    try:
        data = path.read_bytes()
    except OSError as exc:
        fail(f"could not read {path}: {exc}")

    digest = sha256(data)
    if digest != SOURCE_SHA256:
        fail(
            f"{path} is not the expected stock firmware.\n"
            f"  expected sha256: {SOURCE_SHA256}\n"
            f"  actual sha256:   {digest}"
        )

    stored_crc = int.from_bytes(data[:4], "little")
    actual_crc = zlib.crc32(data[4:]) & 0xFFFFFFFF
    if stored_crc != actual_crc:
        fail(f"{path} has an invalid OP-1 package CRC")

    try:
        raw_tar = lzma.decompress(data[4:], format=lzma.FORMAT_ALONE)
    except lzma.LZMAError as exc:
        fail(f"could not decompress {path}: {exc}")

    raw_digest = sha256(raw_tar)
    if raw_digest != SOURCE_RAW_SHA256:
        fail(
            "decompressed stock firmware did not match the expected raw tar.\n"
            f"  expected sha256: {SOURCE_RAW_SHA256}\n"
            f"  actual sha256:   {raw_digest}"
        )

    return data, raw_tar


def patch_bytes(source: bytes) -> bytes:
    compressed_patch = base64.b85decode("".join(PATCH_B85.split()).encode("ascii"))
    compressed_digest = sha256(compressed_patch)
    if compressed_digest != PATCH_ZLIB_SHA256:
        fail("embedded patch data is corrupt")

    patch = zlib.decompress(compressed_patch)
    cursor = 0
    if patch[cursor : cursor + 4] != b"SQP1":
        fail("embedded patch has an unknown format")
    cursor += 4

    source_len, target_len = struct.unpack_from("<QQ", patch, cursor)
    cursor += 16
    if source_len != len(source):
        fail(f"source raw tar length mismatch: {len(source)} != {source_len}")

    out = bytearray()
    while cursor < len(patch):
        opcode = patch[cursor]
        cursor += 1
        if opcode == 0xFF:
            break
        if opcode == 0x00:
            size = struct.unpack_from("<I", patch, cursor)[0]
            cursor += 4
            out += patch[cursor : cursor + size]
            cursor += size
        elif opcode == 0x01:
            source_offset, size = struct.unpack_from("<II", patch, cursor)
            cursor += 8
            out += source[source_offset : source_offset + size]
        else:
            fail(f"embedded patch has bad opcode {opcode}")

    if len(out) != target_len:
        fail(f"patched raw tar length mismatch: {len(out)} != {target_len}")

    raw_digest = sha256(out)
    if raw_digest != TARGET_RAW_SHA256:
        fail(
            "patched raw tar did not match the expected target.\n"
            f"  expected sha256: {TARGET_RAW_SHA256}\n"
            f"  actual sha256:   {raw_digest}"
        )
    return bytes(out)


def build_op1(raw_tar: bytes) -> bytes:
    compressed = lzma.compress(raw_tar, format=lzma.FORMAT_ALONE, preset=6)
    crc = zlib.crc32(compressed) & 0xFFFFFFFF
    return crc.to_bytes(4, "little") + compressed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Patch stock OP-1 firmware #246 into the scale quantized build."
    )
    parser.add_argument("input", nargs="?", default=SOURCE_NAME, help="stock input .op1")
    parser.add_argument("output", nargs="?", default=TARGET_NAME, help="patched output .op1")
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="overwrite the output file if it already exists",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    if output_path.exists() and not args.force:
        fail(f"{output_path} already exists; pass --force to overwrite it")

    _, source_raw = read_stock_package(input_path)
    target_raw = patch_bytes(source_raw)
    output_data = build_op1(target_raw)

    output_digest = sha256(output_data)
    if output_digest != TARGET_SHA256:
        fail(
            "rebuilt OP-1 package did not match the expected target.\n"
            f"  expected sha256: {TARGET_SHA256}\n"
            f"  actual sha256:   {output_digest}\n"
            "This usually means this Python build uses different LZMA output."
        )

    try:
        output_path.write_bytes(output_data)
    except OSError as exc:
        fail(f"could not write {output_path}: {exc}")

    print(f"wrote {output_path}")
    print(f"sha256 {output_digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
