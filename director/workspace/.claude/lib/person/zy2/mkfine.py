import json; S=420
L=[(x,y,S) for y in(30,350,670,960) for x in(110,360,610)]; json.dump([("bald_2.png","f",L)],open("fine.json","w")); print(len(L))
