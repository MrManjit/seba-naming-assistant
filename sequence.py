"""Read-only Schneider-only ordering evidence; does not alter mappings."""
import re
from collections import Counter

def sequence_evidence(query, results, official, generated=None):
    stack=list(dict.fromkeys(r['name'] for r in results if r.get('source')=='Reviewed stack mapping'))
    # Always analyze the generated candidate, including when no stack match exists.
    candidates=list(stack)
    if generated and generated not in candidates:candidates.append(generated)
    if not candidates:return {'status':'insufficient_evidence','candidates':[],'preferred':None,'basis':'No candidate available for Schneider ordering analysis.'}
    names=list({r['name'] for group in official.values() for r in group})
    # Compare both full candidate occurrences and adjacent component order.
    # Component splits use uppercase boundaries, avoiding arbitrary substrings.
    def tokens(s):return re.findall(r'[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|\d+',s)
    rows=[]
    for candidate in candidates:
        pieces=tokens(candidate)
        exact=[n for n in names if n.casefold()==candidate.casefold()]
        containing=[n for n in names if candidate.casefold() in n.casefold() and n.casefold()!=candidate.casefold()]
        pair_examples=[]
        if len(pieces)>=2:
            for n in names:
                lower=n.casefold(); positions=[lower.find(t.casefold()) for t in pieces]
                if all(i>=0 for i in positions) and positions==sorted(positions):pair_examples.append(n)
        examples=list(dict.fromkeys(exact+containing+pair_examples))[:8]
        rows.append({'name':candidate,'candidate_type':'Reviewed stack' if candidate in stack else 'Generated suggestion','exact_count':len(exact),'containing_count':len(containing),'ordered_count':len(pair_examples),'examples':examples,'score':len(exact)*5+len(containing)*2+len(pair_examples)})
    rows.sort(key=lambda r:(-r['score'],r['name']))
    best=rows[0]['score'];winners=[r for r in rows if r['score']==best]
    status='supported' if best>0 and len(winners)==1 else ('ambiguous' if best>0 else 'insufficient_evidence')
    return {'status':status,'candidates':rows,'preferred':winners[0]['name'] if status=='supported' else None,'basis':'Observed Schneider name/component ordering only; no approval inferred.'}


def extended_sequence(query, components, official, generated=None):
    """Provisional ordering of known components; never claims approval.

    Known means a component has Schneider-derived evidence or is observed as
    a standalone abbreviation in Schneider names. Unknown components are
    appended only as a low-confidence alternative, not a definitive rule.
    """
    parts=[{'word':str(c.get('word','')),'abbreviation':str(c.get('abbreviation','')),
            'source':str(c.get('source',''))} for c in (components or []) if c.get('abbreviation')]
    if not parts:
        return {'status':'insufficient_evidence','recognized':[],'unmatched':[],
                'suggestion':None,'alternatives':[],'examples':[],
                'reason':'No components available for partial sequence analysis.'}
    names=sorted({r['name'] for group in official.values() for r in group})
    # A fallback is not treated as a known Schneider abbreviation.
    known=[p for p in parts if p['source'] not in ('Fallback, review','Number')]
    unknown=[p for p in parts if p not in known]
    if not unknown:
        return {'status':'all_components_recognized','recognized':known,'unmatched':[],
                'suggestion':generated,'alternatives':[], 'examples':[],
                'reason':'All components are recognized; use the Schneider sequence evidence above for ordering.'}
    if not known:
        return {'status':'insufficient_evidence','recognized':[],'unmatched':unknown,
                'suggestion':generated,'alternatives':[], 'examples':[],
                'reason':'No recognized Schneider components. Natural input order remains provisional.'}
    # Compare order of known components only, allowing other Schneider tokens
    # between them; use actual occurrence positions rather than character sort.
    abbr=[p['abbreviation'] for p in known]
    matches=[]
    for name in names:
        start=0;ok=True
        for token in abbr:
            index=name.casefold().find(token.casefold(),start)
            if index<0:ok=False;break
            start=index+len(token)
        if ok:matches.append(name)
    core=''.join(abbr);tail=''.join(p['abbreviation'] for p in unknown)
    candidate=core+tail
    natural=generated or ''.join(p['abbreviation'] for p in parts)
    alternatives=[natural] if natural!=candidate else []
    # With one known token, the relative position of an unknown component
    # cannot be established. Show both directions without choosing definitively.
    if len(known)==1 and tail:
        prefix=tail+core
        if prefix!=candidate and prefix not in alternatives:alternatives.append(prefix)
    return {'status':'partial_evidence' if matches else 'insufficient_evidence',
            'recognized':known,'unmatched':unknown,'suggestion':candidate,
            'alternatives':alternatives,'examples':matches[:8],
            'supporting_count':len(matches),
            'reason':('Recognized components follow the input order found in Schneider names; '
                      'unmatched components are appended provisionally. Their position is not verified.'
                      if matches else 'No Schneider example confirms the recognized sequence; appended words are provisional.')}
