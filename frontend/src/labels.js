// PDFs have pages, photo sets have photos and recordings have minutes.

const UNITS = { pdf: 'page', photo: 'photo', audio: 'minute' }

export function count(kind, number) {
  const text = `${number} ${UNITS[kind]}${number === 1 ? '' : 's'}`
  return kind === 'audio' ? `About ${text}` : text
}

export function place(kind, number) {
  const unit = UNITS[kind]
  return `${unit[0].toUpperCase()}${unit.slice(1)} ${number}`
}
