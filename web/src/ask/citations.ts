export type AnswerPart = {
  text: string
  /** IDs of the fragments that support the text. */
  citations: string[]
}

const CITATIONS = /((?:\s*\[f\d+\])+)/
const UNFINISHED_CITATION = /\s*\[(?:f\d*)?$/
const END_OF_SENTENCE = /(?<=[.!?])\s+/

/**
 * Separates the sentences that cite a fragment from those that do not.
 *
 * "Yes. It takes a lock [f2]." has three parts: "Yes. ", "It takes a lock", which
 * cites f2, and ".".
 */
export function parseAnswer(answer: string): AnswerPart[] {
  const parts: AnswerPart[] = []
  // The odd positions are the citations of the text before them.
  const pieces = answer.replace(UNFINISHED_CITATION, '').split(CITATIONS)

  for (let index = 0; index < pieces.length; index += 2) {
    const text = pieces[index] ?? ''
    const citations = pieces[index + 1]?.match(/f\d+/g) ?? []
    if (citations.length === 0) {
      parts.push({ text, citations })
      continue
    }
    const cited = text.split(END_OF_SENTENCE).at(-1) ?? ''
    parts.push({
      text: text.slice(0, text.length - cited.length),
      citations: [],
    })
    parts.push({ text: cited, citations })
  }
  return parts.filter((part) => part.text || part.citations.length > 0)
}
