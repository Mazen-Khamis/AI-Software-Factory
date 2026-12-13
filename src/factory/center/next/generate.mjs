import {compile} from 'json-schema-to-typescript'
import {mkdir, readFile, readdir, writeFile} from 'node:fs/promises'

const folder = '../../../../docs/03-architecture/spec/command-center/schemas'
await mkdir('generated', {recursive:true})
for (const file of await readdir(folder)) {
  const name = file.split('.')[0]
  const schema = JSON.parse(await readFile(folder + '/' + file, 'utf8'))
  schema.title = name[0].toUpperCase() + name.slice(1)
  delete schema.$id
  const types = await compile(schema, schema.title, {bannerComment:'', format:false})
  await writeFile('generated/' + name + '.ts', types)
}
