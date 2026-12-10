// +Human: the Plugins and Skills pages never download upstream's published library (codemod C0196 in
// alfred-build): they list what is installed. vitest's setup files switch the download on for upstream's own
// tests; here it is off, as shipped.
import { QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { queryClient } from '@/lib/query-client'
import { $agentPlugins, $agentPluginsStatus } from '@/store/agent-plugins'
import { $gatewayState } from '@/store/session'
import { $shellChoice } from '@/store/shell-variant'

import { PageSearchShell } from '../../page-search-shell'
import { PluginsTab } from '../plugins/plugins-tab'

import { fetchCatalog } from './catalog-data'
import { $catalogCardView } from './store'

const requestGateway = vi.fn(async (): Promise<unknown> => ({ plugins: $agentPlugins.get() }))

vi.mock('@/app/gateway/hooks/use-gateway-request', () => ({ useGatewayRequest: () => ({ requestGateway }) }))

const flag = globalThis as { __CATALOG_LIBRARY_FEED__?: boolean }
const network = vi.fn(async () => {
  throw new Error('the library was requested')
})

beforeEach(() => {
  flag.__CATALOG_LIBRARY_FEED__ = false
  vi.stubGlobal('fetch', network)
  network.mockClear()
  $gatewayState.set('open')
  $agentPluginsStatus.set('ready')
  $agentPlugins.set(
    ['brain', 'odoo'].map(name => ({
      key: name,
      name,
      description: `${name} plugin`,
      source: 'git',
      status: 'enabled',
      version: '1'
    }))
  )
})

afterEach(() => {
  cleanup()
  flag.__CATALOG_LIBRARY_FEED__ = true
  $shellChoice.set(null)
  queryClient.clear()
  vi.unstubAllGlobals()
})

async function renderPlugins() {
  let container!: HTMLElement

  await act(async () => {
    ;({ container } = render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <PageSearchShell onSearchChange={() => undefined} searchHidden searchPlaceholder="Search plugins" searchValue="">
            <PluginsTab agentControls={false} onQueryChange={() => undefined} profile={null} query="" />
          </PageSearchShell>
        </MemoryRouter>
      </QueryClientProvider>
    ))
  })

  return container
}

describe('the library feed is off', () => {
  it('answers with no rows and no request', async () => {
    expect(await fetchCatalog('plugins')).toEqual([])
    expect(await fetchCatalog('skills')).toEqual([])
    expect(network).not.toHaveBeenCalled()
  })

  it('is what the opt-in flag switches back on', async () => {
    flag.__CATALOG_LIBRARY_FEED__ = true
    await expect(fetchCatalog('plugins')).rejects.toThrow('the library was requested')
    expect(network).toHaveBeenCalledTimes(1)
  })

  it.each([
    ['redesign', null, true],
    ['classic cards', false, true],
    ['classic list', false, false]
  ] as const)('lists the installed plugins in the %s shell and offers nothing of upstream', async (_shell, choice, cards) => {
    $shellChoice.set(choice)
    $catalogCardView.set(cards)
    const page = await renderPlugins()

    expect(network).not.toHaveBeenCalled()

    for (const name of ['brain', 'odoo']) {
      expect(screen.getAllByRole('button', { name }).length).toBeGreaterThan(0)
    }

    expect(screen.queryByText('Could not load the catalog')).toBeNull()
    // the "Build for … / Submit Mod" banner addresses upstream's library
    expect(screen.queryByRole('button', { name: /Submit Mod/ })).toBeNull()
    expect(page.querySelector('.catalog-developer')).toBeNull()
  })
})
