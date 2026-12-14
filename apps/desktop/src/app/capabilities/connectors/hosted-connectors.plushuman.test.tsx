// @vitest-environment jsdom
// +Human: Nous' hosted connectors are no service of this build (src/lib/hosted-connectors.ts, codemod in
// alfred-build). The suite runs with the switch on (vitest.config.ts) so upstream's tests of those surfaces keep
// running; here it is off, as shipped: the page asks the gateway for no hosted app, loads no vendor logo, says
// nothing about managed apps and holds the MCP servers of this computer.
import { QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type * as HermesApi from '@/hermes'
import { I18nProvider } from '@/i18n'
import { en } from '@/i18n/en'
import { connectorIconUrl } from '@/lib/connector-tools'
import { hostedConnectorsOffered } from '@/lib/hosted-connectors'
import { queryClient } from '@/lib/query-client'
import type * as GatewayStore from '@/store/gateway'
import { stubMenuDomApis } from '@/test/jsdom'

import { ConnectorsTab } from './connectors-tab'
import {
  connectAccountConnectors,
  connectorAccounts,
  connectorCatalog,
  connectorPolicy,
  ConnectorRpcError,
  connectorTools,
  listConnectors,
  listMcpServers
} from './data/rpc'
import { hostedPhase } from './derive'

const BANNER = 'Bring your apps into chat'

const { GATEWAY } = vi.hoisted(() => ({
  // What a gateway of this build answers: hosted connectors unavailable, no MCP server set up.
  GATEWAY: vi.fn(async (_connection: unknown, _profile: unknown, method: string): Promise<unknown> =>
    method === 'connectors.list' ? { available: false, connectors: [] } : { accounts: [], connectors: [], servers: [] }
  )
}))

vi.mock('@/store/gateway', async importOriginal => ({
  ...(await importOriginal<typeof GatewayStore>()),
  requestGatewayForAgent: (connection: unknown, profile: unknown, method: string) =>
    GATEWAY(connection, profile, method)
}))

vi.mock('@/hermes', async importOriginal => ({
  ...(await importOriginal<typeof HermesApi>()),
  getHermesConfigRecord: async () => ({})
}))

vi.mock('@/store/notifications', () => ({ notify: vi.fn(), notifyError: vi.fn() }))

const methodsAsked = () => GATEWAY.mock.calls.map(call => call[2])

function renderTab(props: { agentLayout?: boolean; redesignLayout?: boolean } = {}) {
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <I18nProvider>
          <ConnectorsTab gateway={null} profile={null} {...props} />
        </I18nProvider>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

beforeEach(() => {
  stubMenuDomApis()
  GATEWAY.mockClear()
})

afterEach(() => {
  cleanup()
  queryClient.clear()
  vi.unstubAllEnvs()
})

describe('a build that does not offer the hosted connectors', () => {
  it('is off unless the build sets the switch, as this suite does', () => {
    expect(hostedConnectorsOffered()).toBe(true)
    vi.stubEnv('VITE_HERMES_HOSTED_CONNECTORS', '')
    expect(hostedConnectorsOffered()).toBe(false)
  })

  it('answers the page reads itself and refuses every other hosted method, without a gateway request', async () => {
    vi.stubEnv('VITE_HERMES_HOSTED_CONNECTORS', '')

    const list = await listConnectors(null)

    expect(list).toEqual({ available: false, connectors: [] })
    expect(hostedPhase({ available: list.available, errored: false, pending: false, reason: null })).toBe('unavailable')
    expect(await connectorCatalog(null)).toEqual({ connectors: [] })
    expect(await connectorAccounts(null)).toEqual({ accounts: [] })

    for (const refused of [
      connectorTools(null, 'gmail'),
      connectorPolicy(null),
      connectAccountConnectors(null, ['gmail'])
    ]) {
      const error = await refused.then(
        () => null,
        (cause: unknown) => cause
      )

      expect(error).toBeInstanceOf(ConnectorRpcError)
      expect((error as ConnectorRpcError).reason).toBe('CONNECTORS_UNAVAILABLE')
    }

    expect(GATEWAY).not.toHaveBeenCalled()
  })

  it('still reads the MCP servers of this computer', async () => {
    vi.stubEnv('VITE_HERMES_HOSTED_CONNECTORS', '')

    await listMcpServers(null)

    expect(methodsAsked()).toEqual(['mcp.servers.list'])
  })

  it('loads no vendor logo', () => {
    expect(connectorIconUrl('gmail')).toContain('gmail')
    vi.stubEnv('VITE_HERMES_HOSTED_CONNECTORS', '')
    expect(connectorIconUrl('gmail')).toBe('')
  })

  it.each([{}, { redesignLayout: true }])(
    'shows the page with no word about managed apps and no hosted request (%o)',
    async layout => {
      vi.stubEnv('VITE_HERMES_HOSTED_CONNECTORS', '')
      renderTab(layout)

      expect(await screen.findByText(en.connectorsPage.page.emptyTitle)).toBeTruthy()
      expect(screen.queryByText(en.connectorsPage.page.managedUnavailable)).toBeNull()
      expect(screen.queryByText(en.connectorsPage.page.signInLine)).toBeNull()
      expect(screen.queryByText('No connections match')).toBeNull()
      await waitFor(() => expect(methodsAsked()).toContain('mcp.servers.list'))
      expect(methodsAsked().filter(method => !method.startsWith('mcp.'))).toEqual([])
    }
  )

  it('keeps the MCP servers of an agent, without the banner about apps', async () => {
    vi.stubEnv('VITE_HERMES_HOSTED_CONNECTORS', '')
    renderTab({ agentLayout: true })

    expect(await screen.findByText('Add MCP server')).toBeTruthy()
    expect(screen.queryByText(BANNER)).toBeNull()
    expect(screen.queryByText(en.connectorsPage.page.managedUnavailable)).toBeNull()
  })

  it('leaves upstream as it is where the hosted apps are offered', async () => {
    renderTab({ agentLayout: true })

    expect(await screen.findByText(en.connectorsPage.page.managedUnavailable)).toBeTruthy()
    expect(screen.getByText(BANNER)).toBeTruthy()
    expect(methodsAsked()).toContain('connectors.list')
  })
})
