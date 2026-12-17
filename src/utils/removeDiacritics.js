const LATIN_SEARCH_REPLACEMENTS = {
  "æ": "ae",
  "Æ": "AE",
  "œ": "oe",
  "Œ": "OE",
  "ß": "ss",
  "ẞ": "SS",
  "ø": "o",
  "Ø": "O",
  "đ": "d",
  "Đ": "D",
  "ð": "d",
  "Ð": "D",
  "ł": "l",
  "Ł": "L",
  "þ": "th",
  "Þ": "TH",
  "ı": "i",
  "ħ": "h",
  "Ħ": "H",
  "ŋ": "n",
  "Ŋ": "N",
  "ŧ": "t",
  "Ŧ": "T",
};

export default function removeDiacritics(value = "") {
  return String(value)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[æÆœŒßẞøØđĐðÐłŁþÞıħĦŋŊŧŦ]/g, (character) =>
      LATIN_SEARCH_REPLACEMENTS[character],
    );
}
