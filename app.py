from flask import Flask,render_template,request,jsonify,Response
from engine import lookup,internal,official,manual
import csv,io
app=Flask(__name__)
@app.get('/')
def index():return render_template('index.html',internal_count=sum(map(len,internal.values())),official_count=sum(map(len,official.values())))
@app.get('/api/lookup')
def find():return jsonify(lookup(request.args.get('q','')[:200]))
@app.post('/api/bulk')
def bulk():
 out=io.StringIO();writer=csv.writer(out);writer.writerow(['PhysicalParameter','ExactNames','GeneratedSuggestion','Components'])
 for name in request.form.get('parameters','').splitlines()[:1000]:
  if not name.strip():continue
  x=lookup(name.strip());writer.writerow([name,' | '.join(r['name'] for r in x['results']),x.get('generated') or '',' | '.join(p['word']+'='+p['abbreviation'] for p in x.get('components',[]))])
 return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment;filename=seba_results.csv'})
@app.get('/health')
def health():return {'status':'ok'}
if __name__=='__main__':app.run(debug=True)
