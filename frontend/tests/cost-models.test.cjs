// Event-flow tests use a minimal synthetic DOM, not a browser/layout engine.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
class Element {
    constructor(){this.children=[];this.events={};this.hidden=false;this.value='';this.files=[];this.style={};this.dataset={};this._text='';}
    addEventListener(name,fn){(this.events[name]??=[]).push(fn);}
    emit(name){for(const fn of this.events[name]??[])fn({preventDefault(){},currentTarget:this,target:this});}
    appendChild(child){this.children.push(child);return child;}
    append(...children){children.forEach(c=>this.appendChild(c));}
    replaceChildren(...children){this.children=children;this._text='';}
    set textContent(value){this._text=String(value??'');this.children=[];}
    get textContent(){return this._text+this.children.map(c=>c.textContent).join(' ');}
    setAttribute(name,value){this[name]=value;}
    querySelector(selector){if(selector==='tbody')return this.body??=new Element();return null;}
    click(){this.emit('click');}
}
function attr(text,name){return [...text.matchAll(/([\w-]+)="([^"]*)"/g)].find(match=>match[1]===name)?.[2]??'';}
function boot(responses={}){
    const root=path.join(__dirname,'..');
    const html=fs.readFileSync(path.join(root,'cost_models.html'),'utf8');
    const nodes=new Map(),buttons=[],panels=[],ready=[],calls=[];
    for(const m of html.matchAll(/<(\w+)\b([^>]*)>/g)){
        const [,tag,attrs]=m;
        const el=new Element();el.id=attr(attrs,'id');el.name=attr(attrs,'name');el.type=attr(attrs,'type');el.value=attr(attrs,'value');el.hidden=/\bhidden\b/.test(attrs);
        if(el.id)nodes.set(el.id,el);
        if(attr(attrs,'class').split(' ').includes('panel'))panels.push(el);
        if(tag==='button'){el.dataset.panel=attr(attrs,'data-panel');el.dataset.open=attr(attrs,'data-open');buttons.push(el);}
    }
    for(const m of html.matchAll(/<form\b([^>]*)>([\s\S]*?)<\/form>/g)){
        const form=nodes.get(attr(m[1],'id'));const fields=[];
        for(const f of m[2].matchAll(/<(input|select|textarea)\b([^>]*)>/g)){
            const el=nodes.get(attr(f[2],'id'))??new Element();
            el.name=attr(f[2],'name');el.type=attr(f[2],'type');el.value=attr(f[2],'value');
            if(f[1]==='select')el.value=m[2].slice(f.index).match(/<option value="([^"]*)"/)?.[1]??'';
            if(el.name)fields.push(el);
        }
        fields.namedItem=name=>fields.find(f=>f.name===name);form.elements=fields;
    }
    nodes.get('sourceType').value='ahtr';
    nodes.get('sourceFile').files=[new File(['test'],'AHTR.csv')];
    nodes.get('trainingFile').files=[new File(['test'],'projects.csv')];
    const document={getElementById:id=>nodes.get(id),createElement:()=>new Element(),addEventListener:(name,fn)=>ready.push(fn),
        querySelectorAll:selector=>selector==='.panel'?panels:selector==='[data-panel]'?buttons.filter(b=>b.dataset.panel):selector==='[data-open]'?buttons.filter(b=>b.dataset.open):buttons.filter(b=>b.type==='submit')};
    const world={document,File,Blob,FormData,URL,fetch:async(url,options)=>{
        const body=typeof options?.body==='string'?JSON.parse(options.body):null;calls.push({url,body});
        const response=responses[url];
        if(!response)throw new Error('Unexpected endpoint '+url);
        if(response.delay)await new Promise(r=>setTimeout(r,response.delay));
        if(response.error)return {ok:false,json:async()=>({detail:response.error})};
        return {ok:true,json:async()=>response};
    }};
    world.window=world;world.location={protocol:'http:'};
    const context=vm.createContext(world);
    vm.runInContext(fs.readFileSync(path.join(root,'js/api-client.js'),'utf8'),context);
    vm.runInContext(fs.readFileSync(path.join(root,'js/cost-models.js'),'utf8'),context);
    ready.forEach(fn=>fn());
    return {get:id=>nodes.get(id),calls,set:(form,name,value)=>nodes.get(form).elements.namedItem(name).value=String(value),async settle(){
        for(let i=0;i<100&& !nodes.get('busy').hidden;i++)await new Promise(r=>setTimeout(r,1));
        assert.equal(nodes.get('busy').hidden,true,'event flow did not settle');
    }};
}
function inputResponse(ready=true){return {status:'success',data:[{'Account No.':'211',Item:'Part','Row Type':'account','Factory Cost':100,Materials:30,Labor:20,Total:150}],
    analysis:{totals:{'Factory Cost':100,Materials:30,Labor:20,Total:150},input_rows:1,cost_rows:1,prediction_ready:ready,blocking_issues:ready?[]:[{message:'Source total mismatch'}]},warnings:ready?[]:[{message:'Source total mismatch'}]};}
async function load(app){app.get('inputForm').emit('submit');await app.settle();}
test('reference data displays factory composition and source provenance',async()=>{
    const app=boot({'/api/process-csv':inputResponse()});await load(app);
    assert.equal(app.get('referenceTotal').textContent,'150');
    assert.match(app.get('components').textContent,/Factory Cost.*100/);
    assert.match(app.get('loadedSource').textContent,/AHTR.csv/);
    assert.equal(app.get('sourceTable').querySelector('tbody').children.length,1);
});
test('large source tables page rows without dropping export data',async()=>{
    const result=inputResponse();result.data=Array.from({length:250},(_,i)=>({...result.data[0],'Account No.':String(900000+i)}));result.analysis.input_rows=250;
    const app=boot({'/api/process-csv':result});await load(app);
    assert.equal(app.get('sourceTable').querySelector('tbody').children.length,100);
    app.get('nextRows').emit('click');app.get('nextRows').emit('click');
    assert.equal(app.get('sourceTable').querySelector('tbody').children.length,50);
    assert.match(app.get('rowPage').textContent,/250 of 250/);
    assert.equal(app.get('nextRows').disabled,true);
    app.get('previousRows').emit('click');assert.equal(app.get('sourceTable').querySelector('tbody').children.length,100);
});
test('unreported components are labelled unknown rather than measured zero',async()=>{
    const result=inputResponse();result.data[0]['Factory Cost']=null;result.analysis.totals['Factory Cost']=0;result.analysis.missing_component_counts={'Factory Cost':1};
    const app=boot({'/api/process-csv':result});await load(app);
    assert.match(app.get('components').textContent,/Factory Cost \(1 missing\).*Not available/);
});
test('unreconciled references cannot enter the scenario model',async()=>{
    const app=boot({'/api/process-csv':inputResponse(false)});await load(app);
    app.get('scenarioForm').emit('submit');await app.settle();
    assert.match(app.get('error').textContent,/Source total mismatch/);
    assert.equal(app.calls.length,1);
});
test('scenario fields reach API and results retain assumptions',async()=>{
    const estimate={reference_total:150,estimated_total:180,cost_per_kw:null,components:{'Factory Cost':120,Materials:36,Labor:24},validation:{message:'Assumption based'},sensitivity:[],scenario_range:null};
    const app=boot({'/api/process-csv':inputResponse(),'/api/estimate-scenario':{estimate}});await load(app);
    app.set('scenarioForm','currency','USD');app.set('scenarioForm','cost_scope','direct_construction');app.set('scenarioForm','target_cost_index',1.2);
    app.get('scenarioForm').emit('submit');await app.settle();
    assert.equal(app.calls[1].body.target_cost_index,1.2);
    assert.equal(app.calls[1].body.component_multipliers['Factory Cost'],1);
    assert.equal(app.calls[1].body.sensitivity_fraction,.1);
    assert.equal('estimate_class' in app.calls[1].body,false);
    assert.match(app.get('scenarioResult').textContent,/180/);
    app.get('lifecycleResult').hidden=false;
    app.set('lifecycleForm','price_year',2020);app.set('lifecycleForm','electrical_output_mw',320);
    const useEstimate=app.get('scenarioResult').children.find(child=>child.textContent==='Use estimate in project economics');useEstimate.click();
    assert.equal(app.get('lifecycleResult').hidden,true);
    assert.equal(app.get('lifecycleForm').elements.namedItem('construction_schedule').value,'[180]');
    assert.equal(app.get('lifecycleForm').elements.namedItem('price_year').value,'');
    assert.equal(app.get('lifecycleForm').elements.namedItem('electrical_output_mw').value,'');
    app.get('scenarioForm').emit('input');assert.equal(app.get('scenarioResult').hidden,true);
});
test('estimate class is sent as a number and the accuracy range is displayed',async()=>{
    const accuracy_range={class:5,project_definition:'Concept screening',confidence_basis:'Intended to bracket the outcome with about 80% confidence.',narrow:{low:120,high:195},wide:{low:75,high:300},source:'AACE 18R-97 (test source)',caveats:['Caveat one text','Caveat two text']};
    const estimate={reference_total:150,estimated_total:180,cost_per_kw:null,components:{'Factory Cost':120,Materials:36,Labor:24},validation:{message:'Assumption based'},sensitivity:[],scenario_range:null,accuracy_range};
    const app=boot({'/api/process-csv':inputResponse(),'/api/estimate-scenario':{estimate}});await load(app);
    app.set('scenarioForm','estimate_class','5');
    app.get('scenarioForm').emit('submit');await app.settle();
    assert.strictEqual(app.calls[1].body.estimate_class,5);
    const text=app.get('scenarioResult').textContent;
    assert.match(text,/120 to 195/);assert.match(text,/75 to 300/);assert.match(text,/80%/);
    assert.match(text,/AACE 18R-97 \(test source\)/);assert.match(text,/Caveat one text/);assert.match(text,/Caveat two text/);
});
test('scenario result shows unreported components as unknown and lists the unallocated amount',async()=>{
    const r=inputResponse();r.data[0]['Factory Cost']=null;r.analysis.totals['Factory Cost']=0;r.analysis.missing_component_counts={'Factory Cost':1,Materials:0,Labor:0};
    const estimate={reference_total:150,estimated_total:150,cost_per_kw:null,components:{'Factory Cost':0,Materials:30,Labor:20},unallocated_or_rounding_cost:100,sensitivity:[{driver:'Factory Cost',low:150,high:150},{driver:'Materials',low:147,high:153}],validation:{message:'Assumption based'},scenario_range:null};
    const app=boot({'/api/process-csv':r,'/api/estimate-scenario':{estimate}});await load(app);
    app.get('scenarioForm').emit('submit');await app.settle();
    const text=app.get('scenarioResult').textContent;
    assert.match(text,/Factory Cost Not available Materials 30 Labor 20 Unallocated cost \/ source rounding 100/);
    assert.doesNotMatch(text,/Factory Cost 0/);
    assert.match(text,/Factory Cost Not available Not available Materials 147 153/);
});
test('missing projects are not replaced with cost-account training rows',async()=>{
    const app=boot();app.get('statisticalForm').emit('submit');await app.settle();
    assert.match(app.get('error').textContent,/six independent project outcomes/);assert.equal(app.calls.length,0);
});
test('project loading and validation results show measured error',async()=>{
    const records=Array.from({length:6},(_,i)=>({project_id:'P'+i,technology:'test',currency:'USD',cost_scope:'direct_construction',index_series:'test',capacity_mw:100+i*100,total_cost:1000,cost_index:100}));
    const estimate={estimated_total:1200,validation:{mape_pct:8,rmse:90,acceptable:false,message:'Held out projects',held_out_predictions:[{project_id:'P0',actual_normalized_cost:1000,predicted_normalized_cost:1100,absolute_percentage_error:10}]}};
    const app=boot({'/api/process-training-csv':{records,independent_projects:6},'/api/estimate-statistical':{estimate}});
    app.get('trainingForm').emit('submit');await app.settle();
    for(const [k,v]of Object.entries({reference_cost_index:100,target_cost_index:120,target_capacity_mw:350,max_validation_mape_pct:5}))app.set('statisticalForm',k,v);
    app.get('statisticalForm').emit('submit');await app.settle();
    assert.match(app.get('statisticalResult').textContent,/8.00%/);assert.match(app.get('statisticalResult').textContent,/exceeds your acceptance threshold/);
    assert.equal(app.calls[1].body.records.length,6);
});
test('economic inputs convert percentages and preserve missing-value errors',async()=>{
    const analysis={lcoe_per_mwh:80,npv:1000,irr:.08,irr_note:null,annual_cash_flows:[],validation:{message:'Cash flow calculation',capital_scope_note:'Confirm full cost scope'}};
    const app=boot({'/api/analyze-lifecycle':{analysis}});
    const settings={construction_schedule:'[400,600]',currency:'USD',price_year:2026,capital_cost_scope:'total_project',operating_years:40,electrical_output_mw:320,capacity_factor:90,discount_rate:5,annual_fixed_opex:100,variable_opex_per_kwh:.01,fuel_cost_per_kwh:.01,electricity_price_per_kwh:.1};
    for(const [k,v]of Object.entries(settings))app.set('lifecycleForm',k,v);
    app.get('lifecycleForm').emit('submit');await app.settle();
    assert.equal(app.calls[0].body.capacity_factor,.9);assert.equal(app.calls[0].body.discount_rate,.05);
    assert.deepEqual(app.calls[0].body.construction_schedule,[400,600]);
    assert.match(app.get('lifecycleResult').textContent,/8.00%/);assert.match(app.get('lifecycleResult').textContent,/Confirm full cost scope/);
});
test('failed recalculation hides the previous result rather than a false success',async()=>{
    const app=boot({'/api/analyze-lifecycle':{error:'Invalid capacity factor'}});
    app.get('lifecycleResult').hidden=false;
    app.set('lifecycleForm','construction_schedule','[1000]');
    app.get('lifecycleForm').emit('submit');await app.settle();
    assert.equal(app.get('lifecycleResult').hidden,true);assert.match(app.get('error').textContent,/Invalid capacity factor/);
});
test('a reference without a source total row is not reported as reconciled',async()=>{
    const none=inputResponse();none.analysis.controls=[];
    let app=boot({'/api/process-csv':none});await load(app);
    assert.match(app.get('sourceWarnings').textContent,/No source total row was supplied/);
    const warned=inputResponse();warned.analysis.controls=[];warned.warnings=[{message:'Row 3 looks odd'}];
    app=boot({'/api/process-csv':warned});await load(app);
    assert.match(app.get('sourceWarnings').textContent,/Row 3 looks odd/);
    assert.match(app.get('sourceWarnings').textContent,/No source total row was supplied/);
    const one=inputResponse();one.analysis.controls=[{matched:true}];
    app=boot({'/api/process-csv':one});await load(app);
    assert.match(app.get('sourceWarnings').textContent,/No source-total discrepancy detected/);
});
test('factory costs reported in an MSBR-layout file are shown, not folded into the remainder',async()=>{
    const r=inputResponse();r.analysis.missing_component_counts={'Factory Cost':0,Materials:0,Labor:0};
    let app=boot({'/api/process-csv':r});app.get('sourceType').value='msbr';await load(app);
    assert.match(app.get('components').textContent,/Factory Cost.*100/);
    assert.match(app.get('unallocated').textContent,/rounding: 0\./);
    const plain=inputResponse();plain.analysis.totals['Factory Cost']=0;plain.analysis.totals.Total=50;plain.analysis.missing_component_counts={'Factory Cost':1,Materials:0,Labor:0};
    app=boot({'/api/process-csv':plain});app.get('sourceType').value='msbr';await load(app);
    assert.doesNotMatch(app.get('components').textContent,/Factory Cost/);
});
test('a partly reported component is labelled as a known amount in the scenario result',async()=>{
    const r=inputResponse();r.analysis.cost_rows=3;r.analysis.missing_component_counts={'Factory Cost':1,Materials:0,Labor:0};
    const estimate={reference_total:150,estimated_total:150,cost_per_kw:null,components:{'Factory Cost':80,Materials:30,Labor:20},unallocated_or_rounding_cost:20,sensitivity:[],validation:{message:'Assumption based'},scenario_range:null};
    const app=boot({'/api/process-csv':r,'/api/estimate-scenario':{estimate}});await load(app);
    app.get('scenarioForm').emit('submit');await app.settle();
    assert.match(app.get('scenarioResult').textContent,/Factory Cost 80 known Materials 30 Labor 20 Unallocated/);
});
test('a result for inputs edited while the request was in flight is not shown',async()=>{
    const estimate={reference_total:150,estimated_total:180,cost_per_kw:null,components:{'Factory Cost':120,Materials:36,Labor:24},validation:{message:'Assumption based'},sensitivity:[],scenario_range:null};
    const app=boot({'/api/process-csv':inputResponse(),'/api/estimate-scenario':{estimate}});await load(app);
    app.set('scenarioForm','currency','USD');
    app.get('scenarioForm').emit('submit');app.get('scenarioForm').emit('input');await app.settle();
    assert.equal(app.calls.length,2);
    assert.equal(app.get('scenarioResult').hidden,true);
    app.get('scenarioForm').emit('submit');await app.settle();
    assert.equal(app.get('scenarioResult').hidden,false);
    assert.match(app.get('scenarioResult').textContent,/180/);
});
test('a scenario result computed from the previous reference is not shown after reloading',async()=>{
    const estimate={reference_total:150,estimated_total:180,cost_per_kw:null,components:{'Factory Cost':120,Materials:36,Labor:24},validation:{message:'Assumption based'},sensitivity:[],scenario_range:null};
    // The scenario response arrives after the new reference has finished loading.
    const app=boot({'/api/process-csv':inputResponse(),'/api/estimate-scenario':{estimate,delay:20}});await load(app);
    app.set('scenarioForm','currency','USD');
    app.get('scenarioForm').emit('submit');app.get('inputForm').emit('submit');
    await new Promise(r=>setTimeout(r,40));await app.settle();
    assert.equal(app.calls.filter(c=>c.url==='/api/estimate-scenario').length,1);
    assert.equal(app.get('inputResults').hidden,false);
    assert.equal(app.get('scenarioResult').hidden,true);
});
