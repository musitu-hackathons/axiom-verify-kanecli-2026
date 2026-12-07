import {originHandler} from './entrypoints.mjs';
export default {fetch(req,env){return originHandler(req,env,r=>env.MCP_BACKEND.fetch(r))}};
