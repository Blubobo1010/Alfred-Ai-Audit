import { describe, expect, it } from 'vitest'

import { ACCENT_SWATCH_IDS, accentName, accentsFor } from './accents'
import { BUILTIN_THEME_LIST, DEFAULT_SKIN_NAME } from './presets'

// No theme or colour of this build is named after Nous: upstream's "Nous blue" accent and the themes built on it
// are named after the colour. Only what the pickers show changes; the ids stay, so a saved choice, the default
// skin and the model's set_theme values keep working. A theme upstream adds later under that name fails here.
describe('theme and accent names', () => {
  it('no built-in theme shows the name', () => {
    const shown = BUILTIN_THEME_LIST.map(theme => `${theme.label} ${theme.description}`)

    expect(shown.filter(text => /nous/i.test(text))).toEqual([])
  })

  it('no accent swatch shows the name, in either mode', () => {
    const shown = [...accentsFor(false), ...accentsFor(true)].map(swatch => swatch.name)

    expect(shown.filter(name => /nous/i.test(name))).toEqual([])
  })

  it('the blue is called cobalt, under the ids upstream gave it', () => {
    const byName = Object.fromEntries(BUILTIN_THEME_LIST.map(theme => [theme.name, theme.label]))

    expect(byName.nous).toBe('Cobalt')
    expect(byName['nous-alt']).toBe('Cobalt Alt')
    expect(DEFAULT_SKIN_NAME).toBe('nous')
    expect(ACCENT_SWATCH_IDS).toContain('nous')
    expect(accentName('nous')).toBe('Cobalt blue')
  })
})
