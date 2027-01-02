"""nstates.py : light and weather. world = lamp, air (fog), water, exposure ; sky = for nsky.py (through cams.skyjob). east +x, north +y. moon high in the south-east"""
import copy
MOON=(.38,-.62,.56)          # high in the south-south-east; change per shot with mix()
NIGHT=dict(world=dict(sun=MOON,sunk=.55,suncol=(.60,.74,1.),sunang=.9,envk=1.,skyk=1.,expo=.9,fog=.00022,fogh=60.,low=.0035,lowh=5.,air=(.020,.034,.058),beam=(.045,.06,.08),water=(.008,.015,.016),hs=.16,wind=3.),
 sky=dict(cover=.20,scale=.75,dark=1.,sun=MOON,suncol=(.60,.74,1.),sunk=.13,moon=3.6,star=.55,haze=(.022,.036,.060),hazed=14.,sky0=(.0065,.0135,.031),sky1=(.026,.042,.070),mist=.12))
ALTAR=dict(world=dict(NIGHT["world"],sunk=.62,low=.010,lowh=14.),sky=dict(NIGHT["sky"],cover=.10,star=.8))
EAST=dict(world=dict(NIGHT["world"],hs=.30,wind=8.,low=.0015,sunk=.60),sky=dict(NIGHT["sky"],cover=.30,wind=.09))          # the night with the south-east wind
FIRE=dict(world=dict(NIGHT["world"],hs=.30,wind=8.,expo=.2,air=(.050,.024,.017),beam=(.05,.06,.08),glow=(.09,.026,.007),fog=.00009,low=.0012,lowh=22.,sunk=.40,envk=1.),sky=dict(NIGHT["sky"],cover=.44,star=.15,fg=1.5,fx=0.,fy=.5,fr=1.3,haze=(.085,.036,.022),sky1=(.075,.045,.048),wind=.09,sunk=.10))
FOG=dict(world=dict(sun=(.86,-.36,.13),sunk=1.1,suncol=(1.,.80,.60),sunang=3.,envk=1.,skyk=1.,expo=.15,fog=.0016,fogh=70.,low=.016,lowh=7.,air=(.36,.42,.48),beam=(.50,.36,.24),water=(.020,.032,.030),hs=.10,wind=2.),
 sky=dict(cover=.34,scale=.7,dark=1.15,sun=(.86,-.36,.13),suncol=(1.,.72,.50),sunk=.55,haze=(.40,.44,.49),hazed=5.,sky0=(.14,.22,.34),sky1=(.46,.47,.48),mist=1.1))
DAWN=dict(world=dict(sun=(.80,-.52,.17),sunk=4.6,suncol=(1.,.70,.44),sunang=1.,envk=1.,skyk=1.,expo=.35,fog=.00045,fogh=90.,low=.0050,lowh=6.,air=(.34,.36,.40),beam=(.80,.46,.24),water=(.022,.034,.030),hs=.12,wind=2.),
 sky=dict(cover=.30,scale=.8,dark=1.,sun=(.80,-.52,.17),suncol=(1.,.66,.40),sunk=.9,haze=(.46,.40,.38),hazed=11.,sky0=(.10,.20,.38),sky1=(.58,.48,.42),mist=.35))
def mix(S,world={},sky={},sun=None):
    b=copy.deepcopy(S); b["world"].update(world); b["sky"].update(sky)
    if sun is not None: b["world"]["sun"]=sun; b["sky"]["sun"]=sun
    return b
