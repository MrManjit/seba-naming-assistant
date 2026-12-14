const q=document.querySelector('#q');
const box=document.querySelector('#results');

function node(tag,text,cls){
  const element=document.createElement(tag);
  if(text!==undefined) element.textContent=text;
  if(cls) element.className=cls;
  return element;
}

function detailsGroup(parent,title,pillText,open=true){
  const section=node('details',undefined,'group');
  section.open=open;
  const head=node('summary',undefined,'group-head');
  head.append(node('h3',title),node('span',pillText,'pill'));
  section.append(head);
  const body=node('div',undefined,'group-body');
  section.append(body);
  parent.append(section);
  return body;
}

function existingNames(parent,data){
  const exact=data.results||[];
  const related=data.related||[];
  const inputBody=detailsGroup(parent,'Your Input','Physical parameter');
  inputBody.append(node('div',data.query||q.value,'input-value'));
  const existing=detailsGroup(parent,'Existing Names',String(exact.length)+' exact');
  if(!exact.length) existing.append(node('p','No existing name found','empty'));
  for(const item of exact){
    const row=node('div',undefined,'item');
    row.append(node('strong',item.name),node('small',(item.source||'')+(item.detail?' · '+item.detail:'')));
    existing.append(row);
  }
  if(related.length){
    existing.append(node('p','Related names','section-label'));
    for(const item of related.slice(0,12)){
      const row=node('div',undefined,'item');
      row.append(node('strong',item.name),node('small',(item.source||'')+(item.detail?' · '+item.detail:'')));
      existing.append(row);
    }
  }
}

function generatedSuggestion(parent,data){
  const body=detailsGroup(parent,'Generated Suggestion','Requires review');
  body.append(node('div',data.generated||'No suggestion available','generated-name'));
  const components=node('div',undefined,'components');
  for(const component of data.components||[]){
    const chip=node('span',undefined,'component');
    chip.append(node('b',component.word+' → '+component.abbreviation),document.createTextNode(' · '+component.source));
    components.append(chip);
  }
  body.append(components,node('p','Generated suggestions are separate from verified or reviewed mappings.','note'));
  for(const collision of data.collisions||[]){
    body.append(node('p','Abbreviation collision: '+collision.words.join(' and ')+' both use '+collision.abbreviation+'.','collision-note'));
  }
}

function sequenceAnalysis(parent,data){
  const analysis=data.sequence_analysis||{};
  const body=detailsGroup(parent,'Schneider Sequence Analysis','Evidence');
  const evidence=node('div',undefined,'extended-analysis');
  evidence.append(node('h4','Part A · Schneider Sequence Evidence'));
  if(analysis.status==='insufficient_evidence'){
    evidence.append(node('p','Schneider does not provide enough similar examples to confirm this sequence.','note'));
  }else if(analysis.status==='ambiguous'){
    evidence.append(node('p','Some naming components match Schneider patterns, but the evidence is inconclusive.','note'));
  }else if(analysis.preferred){
    evidence.append(node('p','Schneider evidence most strongly supports '+analysis.preferred+'.','note'));
  }
  body.append(evidence);
  for(const candidate of analysis.candidates||[]){
    const item=node('div',undefined,'item');
    item.append(node('strong',candidate.name),node('small',candidate.candidate_type+' · Exact: '+candidate.exact_count+' · Similar names: '+candidate.containing_count+' · Examples: '+(candidate.examples.join(', ')||'none')));
    body.append(item);
  }
  const ext=data.extended_sequence||{};
  const extended=node('div',undefined,'extended-analysis');
  extended.append(node('h4','Part B · Extended Sequence Suggestion'));
  if(ext.suggestion) extended.append(node('div',ext.suggestion,'generated-name'));
  if(ext.status==='insufficient_evidence'){
    extended.append(node('p','Schneider does not provide enough similar examples to confirm this sequence.','note'));
  }else if(ext.status==='partial_evidence'||ext.status==='ambiguous'||ext.status==='some_evidence'){
    extended.append(node('p','Some naming components match Schneider patterns.','note'));
  }else{
    extended.append(node('p',ext.reason||'Schneider sequence evidence is available.','note'));
  }
  const chips=node('div',undefined,'components');
  for(const component of ext.recognized||[]){
    chips.append(node('span',component.word+' → '+component.abbreviation+' · matches patterns','component'));
  }
  for(const component of ext.unmatched||[]){
    chips.append(node('span',component.word+' → '+component.abbreviation+' · unverified','component'));
  }
  extended.append(chips);
  if(ext.alternatives&&ext.alternatives.length){
    extended.append(node('p','Other provisional arrangements: '+ext.alternatives.join(' · '),'note'));
  }
  if(ext.examples&&ext.examples.length){
    const references=node('div',undefined,'matching-examples');
    references.append(node('p','Matching Schneider examples','section-label'));
    const details=ext.example_details||[];
    ext.examples.slice(0,5).forEach((example,index)=>{
      const chip=node('span',undefined,'example-chip');
      chip.append(node('b',example));
      const matched=(details[index]?.matched_components||[])
        .map(component=>component.word+' ('+component.abbreviation+')');
      if(matched.length) chip.append(node('small','Matches: '+matched.join(', ')));
      references.append(chip);
    });
    extended.append(references);
  }
  body.append(extended);
}

function richText(text){
  const fragment=document.createDocumentFragment();
  const parts=text.split(/(\*\*[^*]+\*\*)/g);
  for(const part of parts){
    if(part.startsWith('**')&&part.endsWith('**')){
      fragment.append(node('strong',part.slice(2,-2)));
    }else if(part){
      fragment.append(document.createTextNode(part));
    }
  }
  return fragment;
}

function finalSuggestion(parent,data){
  const recommendation=data.final_recommendation||{};
  const body=detailsGroup(parent,'Final Suggestion','Recommended',true);
  const panel=node('div',undefined,'recommendation');
  panel.append(node('div','Final recommendation','label'));
  const text=node('p',undefined,'final-text');
  text.append(richText(recommendation.text||'No recommendation is available.'));
  panel.append(text);
  body.append(panel);
}

async function run(){
  box.replaceChildren();
  const value=q.value.trim();
  if(!value){box.append(node('p','Enter a physical parameter to search.','empty'));return;}
  const wrap=node('div',undefined,'result-wrap');
  box.append(wrap);
  try{
    const response=await fetch('/api/lookup?q='+encodeURIComponent(value));
    if(!response.ok)throw Error('Search failed');
    const data=await response.json();
    existingNames(wrap,data);
    generatedSuggestion(wrap,data);
    sequenceAnalysis(wrap,data);
    finalSuggestion(wrap,data);
  }catch(error){
    wrap.replaceChildren();
    wrap.append(node('p','Search failed. Please retry.','empty'));
  }
}

document.querySelector('#go').addEventListener('click',run);
q.addEventListener('keydown',event=>{if(event.key==='Enter')run();});
