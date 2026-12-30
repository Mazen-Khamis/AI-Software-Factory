// Browser checks against `factory serve --mock` (ADR-0028): `npm run smoke`, only in the keyless container, never where a key of
// the factory may be in reach. SHOTS=<folder> also keeps a picture of every route in both themes.
import {defineConfig} from '@playwright/test'

const key = Object.keys(process.env).find(name => name.startsWith('FACTORY_'))
if (key) throw Error(key + ' is set: the browser checks run only where no variable of the factory is')

const PORT = 8790
export default defineConfig({
  testDir:'smoke', fullyParallel:true, workers:4, reporter:'line',
  use:{baseURL:'http://127.0.0.1:' + PORT, viewport:{width:1440, height:900}},
  webServer:{command:`python -m factory.cli serve --mock --port ${PORT}`, url:`http://127.0.0.1:${PORT}/`, stderr:'ignore'}
})
