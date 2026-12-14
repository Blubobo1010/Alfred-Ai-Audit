// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { $apiRequestScope } from '@/api/client'
import { SharedMetricsConsentDialog } from '@/components/shared-metrics/consent-dialog'
import { bindDesktopMetrics, resetDesktopMetricsForTests } from '@/store/desktop-metrics'
import type * as GatewayStore from '@/store/gateway'
import { $desktopOnboarding } from '@/store/onboarding'
import { markOnboardingDecided } from '@/store/onboarding-presence'
import {
  $sharedMetricsConsent,
  readSharedMetricsConsent,
  type SharedMetricsConsent,
  sharedMetricsOffered,
  sharedMetricsOfferPending
} from '@/store/shared-metrics'
import { $shellChoice } from '@/store/shell-variant'
import { $usageStatsOfferPlace } from '@/store/usage-stats-offer'

// The suite runs with the switch on (vitest.config.ts) so upstream's tests of the offer keep running; these are
// the product's own values: no question on any surface, and the backend is not even asked.

// Onboarding's due check answered "not due": first-run surfaces are free to show.
markOnboardingDecided()

const UNDECIDED: SharedMetricsConsent = { enabled: false, send: false, decided: false }
const ANSWERED_OFF: SharedMetricsConsent = { enabled: false, send: false, decided: true, reask: false }

const requestGatewayForAgent = vi.fn()

vi.mock('@/store/gateway', async importOriginal => ({
  ...(await importOriginal<typeof GatewayStore>()),
  requestGatewayForAgent: (...args: unknown[]) => requestGatewayForAgent(...args)
}))

const initialScope = $apiRequestScope.get()
const initialOnboarding = $desktopOnboarding.get()

beforeEach(() => {
  // a backend that would have the question open, as upstream's does for a profile that never answered
  requestGatewayForAgent.mockResolvedValue(UNDECIDED)
  $apiRequestScope.set({ connectionId: null, profile: null })
  resetDesktopMetricsForTests()
  bindDesktopMetrics(null, '|default')
  $desktopOnboarding.set({ ...initialOnboarding, configured: true })
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  $shellChoice.set(null)
  resetDesktopMetricsForTests()
  requestGatewayForAgent.mockReset()
  $apiRequestScope.set(initialScope)
  $desktopOnboarding.set(initialOnboarding)
  $sharedMetricsConsent.set(null)
})

describe('a build without shared metrics', () => {
  it('is off unless the build sets the switch, as this suite does', () => {
    expect(sharedMetricsOffered()).toBe(true)
    vi.stubEnv('VITE_HERMES_SHARED_METRICS', '')
    expect(sharedMetricsOffered()).toBe(false)
  })

  it('reads every profile as answered, off, without asking the backend', async () => {
    const request = vi.fn().mockResolvedValue(UNDECIDED)

    expect(await readSharedMetricsConsent(request)).toEqual(UNDECIDED)
    expect(request).toHaveBeenCalledWith('shared_metrics.status')

    vi.stubEnv('VITE_HERMES_SHARED_METRICS', '')
    request.mockClear()

    expect(await readSharedMetricsConsent(request)).toEqual(ANSWERED_OFF)
    expect(request).not.toHaveBeenCalled()
    // even a backend that says the question is open gets no offer
    expect(sharedMetricsOfferPending(UNDECIDED)).toBe(false)
  })

  it.each([
    ['classic', false],
    ['redesign', true]
  ])('offers nothing in the %s shell: no strip, no sidebar card, no tray item', async (_name, portal) => {
    $shellChoice.set(portal)

    // upstream's host, for contrast: the open question becomes an offer
    const offered = render(<SharedMetricsConsentDialog enabled profile="default" />)

    await waitFor(() => expect(sharedMetricsOfferPending($sharedMetricsConsent.get())).toBe(true))
    expect($usageStatsOfferPlace.get()).toBe(portal ? 'card' : null)
    offered.unmount()

    vi.stubEnv('VITE_HERMES_SHARED_METRICS', '')
    requestGatewayForAgent.mockClear()
    render(<SharedMetricsConsentDialog enabled profile="default" />)

    await waitFor(() => expect($sharedMetricsConsent.get()).toEqual(ANSWERED_OFF))
    expect(sharedMetricsOfferPending($sharedMetricsConsent.get())).toBe(false)
    expect($usageStatsOfferPlace.get()).toBeNull()
    expect(requestGatewayForAgent).not.toHaveBeenCalled()
  })
})
