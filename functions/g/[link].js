// An invite to a group. The preview says no more than that: a link can travel.
import { page } from "../s/[id].js";
export const onRequest = ({ request, env }) => page(env, request, "You're invited to a group on Nod", "Share slips and codes, and talk about the games.");
