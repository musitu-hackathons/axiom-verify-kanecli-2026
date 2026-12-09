// Credential-free candidate. No live deployment or provider access.
export async function frontProbe(){return new Response(null,{status:403})}
export async function originProbe(){return new Response(null,{status:403})}
