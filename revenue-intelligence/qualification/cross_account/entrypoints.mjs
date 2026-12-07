// Qualification-only test-first placeholders. No deployment.
export async function frontHandler(){return new Response(null,{status:503})}
export async function originHandler(){return new Response(null,{status:403})}
