/**
 * Nous' hosted connectors (app accounts connected through Nous' servers, usable only with a Nous sign-in) are no
 * service of this build: the Connectors page lists the servers on this computer, asks the gateway for no hosted
 * app and loads no vendor logo (the gateway refuses the same methods: hermes_cli/hosting.py). Off unless the
 * build sets VITE_HERMES_HOSTED_CONNECTORS=1, which only the tests of those surfaces do (vitest.config.ts).
 */
export const hostedConnectorsOffered = (): boolean => import.meta.env.VITE_HERMES_HOSTED_CONNECTORS === '1'
