const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname,'../js/api-client.js'),'utf8');
function client() {
    const calls=[];
    const context=vm.createContext({window:{location:{protocol:'http:'}},fetch:async (url,options)=>{
        calls.push({url,body:options?.body ? JSON.parse(options.body) : null});
        return {ok:true,json:async()=>({status:'success'})};
    }});
    vm.runInContext(source,context);
    return {context,calls};
}
test('chart carries the same selection policy and global row IDs',async()=>{
    const {context,calls}=client();
    await vm.runInContext("accertAPI.generateChartData([], 'bar', 'factory', 'category', false, ['row-2'])",context);
    assert.deepEqual(JSON.parse(JSON.stringify(calls[0])),{url:'/api/generate-chart-data',body:{data:[],chart_type:'bar',cost_type:'factory',group_by:'category',use_leaf_only:false,selected_row_ids:['row-2']}});
});
test('all three financial tools reach their endpoints',async()=>{
    const {context,calls}=client();
    await vm.runInContext("accertAPI.estimateScenario([], {currency:'USD'})",context);
    await vm.runInContext("accertAPI.estimateStatistical([], {technology:'test'})",context);
    await vm.runInContext("accertAPI.analyzeLifecycle({operating_years:1})",context);
    assert.deepEqual(calls.map(c=>c.url),['/api/estimate-scenario','/api/estimate-statistical','/api/analyze-lifecycle']);
});
test('unknown and zero costs have distinct display and export',()=>{
    const {context}=client();
    assert.equal(context.window.AccertUtils.formatValue(null),'—');
    assert.equal(context.window.AccertUtils.formatValue(0),'$0');
    const csv=context.window.AccertUtils.exportCSV([{'Account No.':'211',Item:'Test','Factory Cost':null,Materials:0,Labor:0,Total:0,'Row Type':'account'}],'ahtr');
    assert.match(csv,/Factory Cost/);
    assert.match(csv,/211,Test,,0,0,0/);
});
test('default API base URL depends on hosting origin and honours the override',()=>{
    const base=window=>{
        const context=vm.createContext({window});
        vm.runInContext(source,context);
        return vm.runInContext('accertAPI.baseURL',context);
    };
    const pages={protocol:'https:',hostname:'user.github.io'};
    assert.equal(base({location:{...pages}}),'http://localhost:8000');
    assert.equal(base({location:{...pages},ACCERT_API_BASE_URL:'https://api.example'}),'https://api.example');
    assert.equal(base({location:{protocol:'http:',hostname:'localhost'}}),'');
});
test('structured validation errors remain readable',async()=>{
    const {context}=client();
    context.fetch=async()=>({ok:false,json:async()=>({detail:[{loc:['body','capacity_factor'],msg:'must be positive'}]})});
    await assert.rejects(vm.runInContext('accertAPI.healthCheck()',context),/capacity_factor: must be positive/);
});
test('HTML inline scripts and new UI scripts parse',()=>{
    const root=path.join(__dirname,'..');
    for(const file of fs.readdirSync(root).filter(f=>f.endsWith('.html'))){
        const html=fs.readFileSync(path.join(root,file),'utf8');
        for(const match of html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)){
            if(match[1].trim()) assert.doesNotThrow(()=>new vm.Script(match[1],{filename:file}));
        }
    }
    assert.doesNotThrow(()=>new vm.Script(fs.readFileSync(path.join(root,'js/cost-models.js'),'utf8')));
});
