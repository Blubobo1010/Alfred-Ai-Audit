// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'

import { backupPaletteEntries } from '@/app/settings/backup-palette'
import { en } from '@/i18n/en'
import { transferAvailable } from '@/lib/hermes-cloud-agents'
import { hostedCloudOffered } from '@/lib/hosted-cloud'

// The suite runs with the switch on (vitest.config.ts) so upstream's tests of the hosted cloud keep running;
// these are the product's own values.
describe('a build that does not offer the hosted cloud', () => {
  afterEach(() => vi.unstubAllEnvs())

  it('is off unless the build sets the switch, as this suite does', () => {
    expect(hostedCloudOffered()).toBe(true)
    vi.stubEnv('VITE_HERMES_HOSTED_CLOUD', '')
    expect(hostedCloudOffered()).toBe(false)
  })

  it('offers no transfer into it: no card in Settings, no command palette row', () => {
    vi.stubEnv('VITE_HERMES_HOSTED_CLOUD', '')

    expect(transferAvailable()).toBe(false)
    expect(backupPaletteEntries(en).map(entry => entry.id)).toEqual(['backup-agent'])
  })
})
