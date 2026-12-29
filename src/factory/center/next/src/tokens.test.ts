// The tokens (QR-024, ADR-0017, skill command-center-ui): readable in both themes, and the only colours and fonts of the sources.
import {readFileSync,readdirSync} from 'node:fs'
import {expect,it} from 'vitest'

const tokens = readFileSync('src/tokens.css','utf8')
const pairs = Object.fromEntries([...tokens.matchAll(/--([a-z]+):\s*light-dark\((#[0-9a-f]+), (#[0-9a-f]+)\)/g)].map(([,name,light,dark]) => [name,{light,dark}]))
const TEXT = ['ink','dim','faint','fn','ok','info','str','warn','plan'], SURFACES = ['bg','bar','ed','soft','raised','tint']

// Relative luminance and contrast as WCAG 2.2 defines them.
function luminance(colour:string) {
  const [red,green,blue] = [1,3,5].map(at => parseInt(colour.slice(at,at + 2),16) / 255).map(part => part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4)
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}
function contrast(one:string, other:string) {
  const [low,high] = [luminance(one),luminance(other)].sort((a,b) => a - b)
  return (high + 0.05) / (low + 0.05)
}

it.each(['light','dark'] as const)('QR-024 every text colour has a contrast of 4.5:1 on every surface, in the theme %s', theme => {
  const weak = TEXT.flatMap(text => SURFACES.map(surface => [text,surface,contrast(pairs[text][theme],pairs[surface][theme])] as const))
    .concat([['on','button',contrast(pairs.on[theme],pairs.button[theme])]]).filter(([,,ratio]) => ratio < 4.5)
  expect(weak).toEqual([])
  for (const surface of ['bg','bar','ed','soft']) expect(contrast(pairs.edge[theme],pairs[surface][theme]), surface).toBeGreaterThanOrEqual(3)   // the border of a control
})

it('QR-024 no other source file holds a colour, a font name or a style of its own, and every token used exists', () => {
  const NAMED = /\b(?:black|white|red|green|blue|yellow|orange|purple|gr[ae]y|pink|cyan|magenta|teal|navy|lime|silver|gold)\b/
  const sources = readdirSync('src').filter(name => /\.(tsx?|css)$/.test(name) && !name.includes('.test.') && name !== 'tokens.css')
  expect(sources.length).toBeGreaterThan(20)
  for (const name of [...sources,'../index.html']) {
    const text = readFileSync('src/' + name,'utf8').replace(/\/\*[\s\S]*?\*\/|^\s*\/\/.*$|\s\/\/ .*$/gm,'')
    expect(text, name).not.toMatch(/#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|light-dark)\(/i)
    expect(text, name).not.toMatch(/style=|\.style\b|@font-face|@import|url\(/)
    if (!name.endsWith('.css')) continue
    for (const [declaration,property,value] of text.matchAll(/([a-z-]+)\s*:\s*([^;{}]+)[;}]/g)) {
      expect(value, declaration).not.toMatch(NAMED)
      if (property === 'font-family' || (property === 'font' && value !== 'inherit')) expect(declaration).toMatch(/var\(--[msd]\)/)
    }
    for (const [,used] of text.matchAll(/var\(--([a-z]+)\)/g)) expect(tokens, used).toContain('--' + used + ':')
  }
})
