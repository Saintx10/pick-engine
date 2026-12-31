// An invite to a climb. The preview says no more than that: a link can travel.
import { page } from "../s/[id].js";
export const onRequest = ({ request, env }) => page(env, request, "Climb with me on Nod", "One stake, step by step. We both see every step land.");
