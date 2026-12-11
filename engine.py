import csv,re
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from learning import enhance_lookup
ROOT=Path(__file__).resolve().parent

def norm(s):return re.sub('[^a-z0-9]','',str(s).lower())
internal=defaultdict(list);official=defaultdict(list);descriptions=defaultdict(list)
manual=defaultdict(list)
with (ROOT/'data/reviewed_stack.csv').open(encoding='utf-8',newline='') as f:
 for row in csv.DictReader(f):
  internal[norm(row['physical_parameter'])].append(row)
with (ROOT/'data/manual_low_priority.csv').open(encoding='utf-8',newline='') as f:
 for row in csv.DictReader(f):
  manual[norm(row['physical_parameter'])].append(row)
with (ROOT/'data/schneider.csv').open(encoding='utf-8',newline='') as f:
 for row in csv.DictReader(f):
  item={'name':row['name'],'description':row['description']};official[norm(row['name'])].append(item);descriptions[norm(row['description'])].append(item)

def base_lookup(q):
 key=norm(q);results=[];related=[];seen=set()
 def add(bucket,name,source,detail):
  marker=(name,source,detail)
  if marker not in seen:seen.add(marker);bucket.append({'name':name,'source':source,'detail':detail})
 for row in internal.get(key,[]):add(results,row['seba_name'],'Reviewed stack mapping',row['physical_parameter'])
 for row in descriptions.get(key,[]):add(results,row['name'],'Schneider description',row['description'])
 for row in official.get(key,[]):add(results,row['name'],'Schneider name',row['description'])
 if not results:
  for row in manual.get(key,[]):add(results,row['seba_name'],'Historical manual mapping (low priority)',row['physical_parameter'])
 if key:
  for rows in official.values():
   for row in rows:
    n,d=norm(row['name']),norm(row['description'])
    if key in n or key in d:add(related,row['name'],'Schneider related',row['description'])
  for k,rows in internal.items():
   if k!=key and SequenceMatcher(None,key,k).ratio()>=0.75:
    for row in rows:add(related,row['seba_name'],'Similar internal',row['physical_parameter'])
 return {'query':q,'results':results,'related':related,'generated':None}
lookup=enhance_lookup(base_lookup,internal,official,descriptions)

from sequence import sequence_evidence, extended_sequence, final_recommendation
_previous_lookup=lookup
def lookup(q):
    result=_previous_lookup(q)
    result["sequence_analysis"]=sequence_evidence(q,result.get("results",[]),official,result.get("generated"))
    result["extended_sequence"]=extended_sequence(q,result.get("components",[]),official,result.get("generated"))
    result["final_recommendation"]=final_recommendation(
        result.get("results",[]),result["sequence_analysis"],result["extended_sequence"],result.get("generated")
    )
    result["collisions"]=result["extended_sequence"].get("collisions",[])
    return result
