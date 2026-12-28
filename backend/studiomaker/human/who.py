import json,os
WHO=json.load(open("person.json")) if os.path.exists("person.json") else {}; HEIGHT=WHO.get("height",1.70); UF=HEIGHT/.905
