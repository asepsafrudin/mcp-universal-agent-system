-- {tab} di teks -> karakter tab asli Word (mengikuti tab stop style paragraf)
function Str(el)
  if not el.text:find("{tab}", 1, true) then return nil end
  local out, rest = {}, el.text
  while true do
    local s, e = rest:find("{tab}", 1, true)
    if not s then break end
    if s > 1 then table.insert(out, pandoc.Str(rest:sub(1, s - 1))) end
    table.insert(out, pandoc.RawInline("openxml", "<w:r><w:tab/></w:r>"))
    rest = rest:sub(e + 1)
  end
  if #rest > 0 then table.insert(out, pandoc.Str(rest)) end
  return out
end
