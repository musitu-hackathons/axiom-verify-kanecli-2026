import issuer from './issuer.mjs';
import {originHandler} from './entrypoints.mjs';
export default {fetch(req,env){return originHandler(req,env,r=>issuer.fetch(r,env))}};
