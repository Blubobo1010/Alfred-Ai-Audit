/**
 * Nous' hosted cloud is no service of this build: Settings offers no move into it and shows no machines of a
 * Nous account (the gateway holds none either: hermes_cli/hosting.py). Off unless the build sets
 * VITE_HERMES_HOSTED_CLOUD=1, which only the tests of those surfaces do (vitest.config.ts).
 */
export const hostedCloudOffered = (): boolean => import.meta.env.VITE_HERMES_HOSTED_CLOUD === '1'
