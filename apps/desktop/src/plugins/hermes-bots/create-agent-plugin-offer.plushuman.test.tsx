// +Human: New Bot offers a Plugins checklist only when the backend has catalog plugins to offer (codemod C0197
// in alfred-build). This build's backend offers none, so Capabilities shows Skills, Tools and MCP, and no
// segment whose whole content would be "No catalog plugins to offer here.".
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { createAgentHarness } from './create-agent-test-utils'
import { translateBots } from './i18n-test-helper'

const mocks = await vi.hoisted(async () => (await import('./create-agent-test-utils')).createMocks())

vi.mock('@hermes/plugin-sdk', async importOriginal =>
  (await import('./create-agent-test-utils')).sdkMock(await importOriginal(), mocks, () => translateBots)
)
vi.mock('./canonical-chat', () => ({ createCanonicalChat: mocks.createCanonicalChat }))
vi.mock('./profile-ops', () => ({ deleteBot: mocks.deleteBot }))
vi.mock('./data', async importOriginal => ({ ...(await importOriginal<object>()), saveBotMeta: mocks.saveBotMeta }))

const { renderDialog } = createAgentHarness(mocks)

const pluginsSegment = () => screen.queryByRole('button', { name: translateBots('editor.plugins') })

const offerCalls = () =>
  mocks.request.mock.calls.filter(([method, params]) => method === 'plugins.manage' && params?.action === 'onboarding')

describe('the catalog plugins New Bot offers', () => {
  it('has no Plugins segment when the backend offers none, as this build does', async () => {
    const base = mocks.request.getMockImplementation()!
    mocks.request.mockImplementation(async (method: string, params?: any) =>
      method === 'plugins.manage' && params?.action === 'onboarding' ? { onboarding: [] } : base(method, params)
    )
    await renderDialog(true)

    fireEvent.click(screen.getByRole('button', { name: 'Capabilities' }))
    fireEvent.click(screen.getByRole('button', { name: 'MCP' }))
    // the staged lists are loaded: the clone source's MCP server is on screen
    await screen.findByRole('checkbox', { name: 'linear' })

    expect(offerCalls()).toHaveLength(1)
    expect(pluginsSegment()).toBeNull()
    expect(screen.queryByText(translateBots('editor.noPlugins'))).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: translateBots('editor.createBot') }))
    await waitFor(() => expect(mocks.createCanonicalChat).toHaveBeenCalledWith('inbox-triage', { kickoff: true }))
    expect(
      mocks.request.mock.calls.filter(([method, params]) => method === 'plugins.manage' && params?.action === 'install')
    ).toEqual([])
  })

  it('shows the segment once a backend offers a plugin', async () => {
    const base = mocks.request.getMockImplementation()!
    mocks.request.mockImplementation(async (method: string, params?: any) =>
      method === 'plugins.manage' && params?.action === 'onboarding'
        ? { onboarding: [{ name: 'notes-app', title: 'Notes' }] }
        : base(method, params)
    )
    await renderDialog(true)

    fireEvent.click(screen.getByRole('button', { name: 'Capabilities' }))
    fireEvent.click(await screen.findByRole('button', { name: translateBots('editor.plugins') }))

    expect(await screen.findByRole('checkbox', { name: 'notes-app' })).toBeTruthy()
  })
})
