// Local synthetic fixture transport only; imports the exact merged issuer.
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createInterface} from 'node:readline';
const root=resolve(process.argv[2]);
const worker=(await import(pathToFileURL(root+'/auth/revenue_v2_oauth_worker.mjs').href)).default;
const db=new DatabaseSync(':memory:');
db.exec(readFileSync(root+'/auth/revenue_v2_oauth_schema.sql','utf8'));
const hash=x=>createHash('sha256').update(x).digest('hex'),now=Math.floor(Date.now()/1000);
const client='contract_client',callback='https://chatgpt.com/connector/oauth/revenue-contract';
for(const [subject,tenant,key] of [['subject-a','tenant-a','a'.repeat(64)],['subject-b','tenant-b','b'.repeat(64)],['subject-unmapped','tenant-c','c'.repeat(64)]])db.prepare('INSERT INTO revenue_members VALUES(?,?,?,?,?,?)').run(subject,tenant,hash(key),now+3600,1,1);
db.prepare('INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)').run(client,callback);
db.prepare('INSERT INTO revenue_clients(client_id,redirect_uri,enabled) VALUES(?,?,1)').run('other_client',callback);
const d1={prepare(sql){return{bind(...args){return{first:async()=>db.prepare(sql).get(...args)??null,run:async()=>({meta:{changes:Number(db.prepare(sql).run(...args).changes)}})}}}}};
const env={REVENUE_OAUTH_DB:d1,REVENUE_INTROSPECTION_CLIENT_ID:'contract-resource',REVENUE_INTROSPECTION_SECRET_SHA256:hash('s'.repeat(64))};
const io=createInterface({input:process.stdin,crlfDelay:Infinity});
for await(const line of io){
 try{
  const x=JSON.parse(line);
  if(x.op==='expire'){db.prepare('UPDATE revenue_tokens SET exp=0 WHERE hash=?').run(hash(x.token));process.stdout.write('{"ok":true}\n');continue}
  if(x.op==='rotate'){db.prepare('UPDATE revenue_members SET generation=generation+1 WHERE subject=?').run(x.subject);process.stdout.write('{"ok":true}\n');continue}
  if(x.op==='disable_client'){db.prepare('UPDATE revenue_clients SET enabled=0 WHERE client_id=?').run(client);process.stdout.write('{"ok":true}\n');continue}
  if(x.op==='enable_client'){db.prepare('UPDATE revenue_clients SET enabled=1 WHERE client_id=?').run(client);process.stdout.write('{"ok":true}\n');continue}
  const r=await worker.fetch(new Request('https://revenue-v2-auth.mftintelligence.com'+x.path,{method:x.method,headers:x.headers,body:x.body}),env);
  process.stdout.write(JSON.stringify({status:r.status,headers:Object.fromEntries(r.headers.entries()),body:await r.text()})+'\n');
 }catch{process.stdout.write('{"bridge_error":true}\n')}
}
db.close();
