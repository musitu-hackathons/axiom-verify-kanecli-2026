// Nonexecuting baseline for a strictly scoped qualification-only challenge.
export async function possession(req,env,scope,now=Math.floor(Date.now()/1000)){return new Response(null,{status:403})}
