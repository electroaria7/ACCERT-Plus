const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const context = vm.createContext({window:{location:{protocol:'http:'}}});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../js/api-client.js'),'utf8'),context);
const rows=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(context.window.AccertUtils.exportCSV(rows,process.argv[2]));
