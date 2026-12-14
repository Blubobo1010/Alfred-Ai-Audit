import { existsSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { describe, expect, it } from 'vitest'

import { BUILTIN_THEME_LIST } from './presets'

// The shipped build fetches no font: no built-in theme carries a stylesheet URL (a theme upstream adds with one
// fails here until its faces are bundled), and the one web face a theme names beyond the bundled JetBrains Mono,
// IBM Plex Mono for ember, is declared by fonts/theme-fonts.css with its files beside it.
const SRC = join(dirname(fileURLToPath(import.meta.url)), '..')
const themeFonts = readFileSync(join(SRC, 'fonts/theme-fonts.css'), 'utf8')
const declared = new Set([...themeFonts.matchAll(/font-family:\s*'([^']+)';/g)].map(match => match[1]))

describe("Desktop's theme fonts ship with it", () => {
  it('every face of the bundled sheet is a file beside it', () => {
    const files = [...themeFonts.matchAll(/url\('\.\/([\w.-]+\.woff2)'\)/g)].map(match => match[1])

    expect(files.length).toBeGreaterThan(0)
    expect(files.filter(name => !existsSync(join(SRC, 'fonts', name)))).toEqual([])
    expect(themeFonts).not.toContain('://')
  })

  it('the renderer entry loads the bundled sheet', () => {
    expect(readFileSync(join(SRC, 'main.tsx'), 'utf8')).toContain("import './fonts/theme-fonts.css'")
  })

  it('the ember theme leads its mono stack with the bundled IBM Plex Mono', () => {
    const ember = BUILTIN_THEME_LIST.find(theme => theme.name === 'ember')

    expect(ember?.typography?.fontMono).toMatch(/^"IBM Plex Mono", /)
    expect(declared).toContain('IBM Plex Mono')
  })

  it.each(BUILTIN_THEME_LIST)('theme $name fetches no stylesheet', theme => {
    expect(theme.typography?.fontUrl ?? '').toBe('')
  })
})
