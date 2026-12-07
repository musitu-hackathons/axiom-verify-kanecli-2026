// Local-only host translation. No authentication bypass in deployed source.
import entry,{RevenueOAuthState} from './issuer_do_qualification.mjs';
export {RevenueOAuthState};
const ORIGIN='https://revenue-v2-auth.mftintelligence.com';
export default {async fetch(req,env){
 const u=new URL(req.url);
 if(u.origin!==ORIGIN && u.hostname!=='127.0.0.1' && u.hostname!=='localhost')return new Response(null,{status:403});
 return entry.fetch(new Request(ORIGIN+u.pathname+u.search,req),env)
}};
