// Run with Node and a generated dedicated chart HTML. Capture the actual Plotly inputs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2], 'utf8');
const code = html.slice(html.lastIndexOf('<script>')+8, html.lastIndexOf('</script>'));
const nodes = new Map();
const element = () => ({children:[],setAttribute(k,v){this[k]=v;},append(e){this.children.push(e);},on(){}});
const get = id => {
    if(!nodes.has(id)) nodes.set(id,element());
    return nodes.get(id);
};
get('trade').selectedIndex=3;
const scope = vm.createContext({
    document:{createElement:element,getElementById:get},
    setInterval:fn=>{scope.tick=fn;return 1;},clearInterval:()=>{},
    Plotly:{react(graph,data,layout){scope.output={data,layout};}}
});
vm.runInContext(code,scope);
function audit(){
    const cutoff=get('date').value;
    for(const t of scope.output.data) assert.ok(t.x.every(day=>day<=cutoff));
    for(const a of scope.output.layout.annotations) if(a.xref==='x') assert.ok(a.x<=cutoff);
}
const initial=get('date').value;
audit();get('back').onclick();assert.ok(get('date').value<initial);
get('next').onclick();assert.equal(get('date').value,initial);
get('play').onclick();scope.tick();assert.ok(get('date').value>initial);get('play').onclick();
for(const b of get('top').children){b.onclick();audit();b.onclick();audit();}
const height=()=> (scope.output.layout.height-50)*(1-scope.output.layout.yaxis.domain[0]);
assert.equal(get('bottom').children.length,5);
for(const b of get('bottom').children){b.onclick();assert.ok(Math.abs(height()-300)<1e-6);}
for(const b of get('bottom').children)b.onclick();
for(let i=0;i<5;i++){get('trade').selectedIndex=i;get('trade').onchange();audit();}
const dates=vm.runInContext('days',scope);
for(const index of [0,1,29,300,dates.length-1]){
    get('date').value=dates[index];get('date').onchange();audit();
    assert.equal(scope.output.data[0].x.length,index+1);
}
get('zoomIn').onclick();get('zoomOut').onclick();
console.log('PASS real chart controller: 5 panes collapse, fixed 300px candle domain, 5 trade sets, play/pause/steps/date/zoom, 7 upper toggles, cutoff across trace dates. Plotly input test; browser rendering not exercised.');
