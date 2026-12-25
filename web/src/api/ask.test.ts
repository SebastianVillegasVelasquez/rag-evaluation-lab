import { readLines } from './ask'

function streamOf(...chunks: Uint8Array[]) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(chunk))
      controller.close()
    },
  })
}

it('joins the lines that the network cuts', async () => {
  const bytes = new TextEncoder().encode('{"text":"“é”"}\n{"type":"done"}\n')
  const oneByOne = [...bytes].map((byte) => Uint8Array.of(byte))
  const lines = []
  for await (const line of readLines(streamOf(...oneByOne))) lines.push(line)
  expect(lines).toEqual(['{"text":"“é”"}', '{"type":"done"}'])
})
