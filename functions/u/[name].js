// A profile's own address
import { page } from "../s/[id].js";
export const onRequest = ({ request, env, params }) => (/^[A-Za-z0-9_]{3,16}$/.test(params.name) ? page(env, request, `${params.name} on Nod`, "See their slips and how they turned out.") : page(env, request, "Nod", "One pick for every match, every day."));
