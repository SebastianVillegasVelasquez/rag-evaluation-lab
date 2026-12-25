/** A piece of the text, which can share its ends with the pieces at its sides. */
export type Piece = { start: number; end: number }

/** A stretch of the text and the pieces that contain it, by their position. */
export type Stretch = { text: string; start: number; pieces: number[] }

/** Cuts at a fixed number of characters, without looking at the words. */
export function cut(text: string, size: number, overlap: number): Piece[] {
  const pieces = [{ start: 0, end: Math.min(size, text.length) }]
  while (pieces.at(-1)!.end < text.length) {
    const start = pieces.at(-1)!.end - overlap
    pieces.push({ start, end: Math.min(start + size, text.length) })
  }
  return pieces
}

/** Divides the text wherever a piece starts or ends. */
export function findStretches(text: string, pieces: Piece[]): Stretch[] {
  const limits = new Set(pieces.flatMap(({ start, end }) => [start, end]))
  const sorted = [...limits].sort((one, other) => one - other)
  return sorted.slice(0, -1).map((start, index) => ({
    text: text.slice(start, sorted[index + 1]),
    start,
    pieces: pieces.flatMap((piece, position) =>
      piece.start <= start && start < piece.end ? [position] : [],
    ),
  }))
}

/** How many pieces start in the middle of a word. */
export function countCutWords(text: string, pieces: Piece[]): number {
  const isInsideWord = ({ start }: Piece) =>
    /^\w\w$/.test(text.slice(start - 1, start + 1))
  return pieces.slice(1).filter(isInsideWord).length
}
