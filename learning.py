"""Drop-in enhancement for SEBA Naming Assistant v5.
Paste `from seba_dictionary_learning_patch import enhance_lookup` into engine.py,
then wrap lookup at the end of engine.py:
`lookup = enhance_lookup(lookup, INTERNAL, OFFICIAL, DESCRIPTIONS)`
Uses existing Schneider dictionary data and leaves internal mappings unchanged.
"""
import re
from collections import Counter, defaultdict
from functools import lru_cache

def words(s):
    s=re.sub(r'([a-z0-9])([A-Z])',r'\1 \2',str(s))
    s=re.sub(r'([A-Z])([A-Z][a-z])',r'\1 \2',s)
    return re.findall(r'[A-Za-z]+|\d+(?:\.\d+)?',s)

def enhance_lookup(original_lookup, internal, official, descriptions):
    # Bootstrap anchors are generic, not parameter-specific overrides.
    anchors={'cooling':'Clg','heating':'Htg','maximum':'Max','minimum':'Min',
             'temperature':'Tmp','setpoint':'Spt','fan':'Fan','status':'Sts',
             'command':'Cmd','alarm':'Alm','air':'Air','supply':'Sa','return':'Ra',
             'outside':'Oa','water':'Wtr','zone':'Zn','room':'Rm','flow':'Fl',
             'pressure':'Pr','enable':'Ena','occupancy':'Occ','power':'Kw'}
    entries={(r['name'],r['description']) for values in official.values() for r in values}
    votes=defaultdict(Counter)
    # Infer abbreviation at beginning, middle, or end by anchoring other words.
    for _ in range(3):
        for name,description in entries:
            ww=[w.lower() for w in words(description)]
            if not (1<=len(ww)<=9):continue
            for i,w in enumerate(ww):
                if w in anchors or len(w)<3:continue
                before=ww[:i];after=ww[i+1:]
                if not all(x in anchors for x in before+after):continue
                prefix=''.join(anchors[x] for x in before)
                suffix=''.join(anchors[x] for x in after)
                if not name.casefold().startswith(prefix.casefold()):continue
                if not name.casefold().endswith(suffix.casefold()):continue
                end=len(name)-len(suffix) if suffix else len(name)
                middle=name[len(prefix):end]
                if 1<=len(middle)<=9 and middle.isalnum():votes[w][middle]+=1
        for word,candidates in votes.items():
            if word in anchors:continue
            candidate,count=candidates.most_common(1)[0]
            if count>=2 or len(candidates)==1:
                anchors[word]=candidate
    # Infer reusable multi-word phrases from repeated Schneider description
    # suffixes and corresponding code suffixes. For example, Exhaust Air
    # Relative Humidity -> EaRh and Room Relative Humidity -> RmRh.
    phrase_votes=defaultdict(Counter)
    suffix_groups=defaultdict(list)
    for code,desc in entries:
        ww=[w.lower() for w in words(desc)]
        for length in range(2,min(5,len(ww))+1):
            suffix_groups[tuple(ww[-length:])].append(code)
    def common_suffix(a,b):
        count=0
        for x,y in zip(a[::-1].lower(),b[::-1].lower()):
            if x!=y:break
            count+=1
        return a[-count:] if count else ''
    for phrase,codes in suffix_groups.items():
        if len(set(codes))<2:continue
        candidates=Counter()
        unique=list(dict.fromkeys(codes))[:35]
        for i,a in enumerate(unique):
            for b in unique[i+1:]:
                suffix=common_suffix(a,b)
                if 2<=len(suffix)<=14:candidates[suffix]+=1
        for abbr,count in candidates.items():
            if count>=2:phrase_votes[phrase][abbr]+=count
    # A compound may also be derived from existing anchors, but only if
    # Schneider evidence exists. Prefer shorter validated suffixes when they
    # are consistent with the suffix of a longer candidate.
    phrases={}
    for phrase,candidates in phrase_votes.items():
        ranked=candidates.most_common()
        best,score=ranked[0]
        # A shorter recurring suffix may be the true phrase token, while
        # a longer common suffix accidentally includes a prefix fragment.
        for candidate,count in ranked:
            if candidate!=best and best.lower().endswith(candidate.lower()) and len(candidate)>=2 and count>=2:
                best=candidate
        # Require at least two independently recurring observations.
        if score>=2 and len(best)<=max(3,4*len(phrase)):
            phrases[phrase]=best
    # Prefer observed Schneider evidence over fallback tokens. Can learn from
    # compounds such as Cooling Demand => ClgDmnd, even if no full-name match.
    @lru_cache(maxsize=1024)
    def generate(parameter):
        ww=words(parameter)
        if not ww:return None,[]
        parts=[];evidence=[];i=0
        while i<len(ww):
            # Longest matching phrase first, irrespective of where it occurs.
            match=None
            for size in range(min(5,len(ww)-i),1,-1):
                phrase=tuple(w.lower() for w in ww[i:i+size])
                if phrase in phrases:
                    match=(size,phrases[phrase]);break
            if match:
                size,abbr=match
                parts.append(abbr)
                evidence.append({'word':' '.join(ww[i:i+size]),'abbreviation':abbr,'source':'Schneider phrase-inferred'})
                i+=size
                continue
            w=ww[i];key=w.lower()
            if key in anchors:
                abbr=anchors[key];origin='Schneider-inferred' if key in votes else 'Naming token'
            elif w.isdigit():abbr=w;origin='Number'
            elif w.isupper() and len(w)<=5:abbr=w;origin='Acronym'
            else:abbr=w[:3].capitalize();origin='Fallback, review'
            parts.append(abbr);evidence.append({'word':w,'abbreviation':abbr,'source':origin})
            i+=1
        return ''.join(parts),evidence
    def lookup(q):
        result=original_lookup(q)
        candidate,parts=generate(q)
        if candidate:
            result['generated']=candidate
            result['components']=parts
        return result
    lookup.learned_tokens=anchors
    lookup.learned_phrases=phrases
    return lookup
