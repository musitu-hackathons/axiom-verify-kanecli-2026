import {frontHandler} from './entrypoints.mjs';
export default {fetch(req,env){return frontHandler(req,env)}};
