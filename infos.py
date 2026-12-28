"""Lê cidade, estado, país e estilo em descrições do YouTube e completa só o que está vazio na lista.

Na dúvida, não preenche: a cidade precisa existir na lista do IBGE (municipios.json, com a capital em primeiro) e, se o texto
citar dois lugares, nenhum vale. Lugar solto no texto só conta numa frase que apresenta a banda, para não pegar estúdio ou show.
"""
import json, os, re, unicodedata

NI = 'Não informado'
ESTADOS = {'AC': 'Acre', 'AL': 'Alagoas', 'AM': 'Amazonas', 'AP': 'Amapá', 'BA': 'Bahia', 'CE': 'Ceará', 'DF': 'Distrito Federal', 'ES': 'Espírito Santo', 'GO': 'Goiás', 'MA': 'Maranhão', 'MG': 'Minas Gerais', 'MS': 'Mato Grosso do Sul', 'MT': 'Mato Grosso', 'PA': 'Pará', 'PB': 'Paraíba', 'PE': 'Pernambuco', 'PI': 'Piauí', 'PR': 'Paraná', 'RJ': 'Rio de Janeiro', 'RN': 'Rio Grande do Norte', 'RO': 'Rondônia', 'RR': 'Roraima', 'RS': 'Rio Grande do Sul', 'SC': 'Santa Catarina', 'SE': 'Sergipe', 'SP': 'São Paulo', 'TO': 'Tocantins'}


def limpa(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))
    return ' '.join(re.findall(r"\w+", s.lower().replace("'", ' ').replace('’', ' ')))


MUN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'municipios.json'), encoding='utf8'))
CID = {}  # nome limpo -> [(cidade, UF, é capital)]
for _u, _l in MUN.items():
    for _i, _c in enumerate(_l):
        CID.setdefault(limpa(_c), []).append((_c, _u, _i == 0))
EST = {limpa(n): u for u, n in ESTADOS.items()}


def cidade_so(nome):
    """Cidade escrita sem o estado: vale se for capital ou se só houver uma com esse nome."""
    l = CID.get(limpa(nome), [])
    cap = [x for x in l if x[2]]
    return (cap or l)[0][:2] if len(l) == 1 or cap else None


def uf_de(s):
    s = s.strip(' .()')
    return s if s in ESTADOS else EST.get(limpa(s))


def partes(valor):
    valor = re.sub(r'\b(brazil|brasil|br)\b\.?', '', valor, flags=re.I)
    return [p for p in (x.strip(' .)(') for x in re.split(r'\s*[,/|()•·]\s*|\s+[-–—]\s+|(?<=\w)-(?=[A-Z]{2}\b)', valor)) if p]


def lugar(valor, so_estado=False):
    """'Santos, SP, Brazil' -> ('Santos', 'SP'); 'Paraná' -> (None, 'PR'); None se não reconhecer."""
    ps = partes(valor)
    if not ps:
        return None
    if so_estado:
        return (None, uf_de(ps[0])) if uf_de(ps[0]) else None
    ufs = {uf_de(p) for p in ps[1:]} - {None}
    if len(ufs) > 1:
        return None
    if ufs:
        u = ufs.pop()
        c = [x for x in CID.get(limpa(ps[0]), []) if x[1] == u]
        return (c[0][0], u) if c else (None, u)
    if len(ps) > 1:
        return None
    c = cidade_so(ps[0])
    return c or ((None, uf_de(ps[0])) if uf_de(ps[0]) else None)


ROTULO = re.compile(r'^\W*(?P<r>[^\W\d][\w ]{2,20}(?:\s*/\s*[\w ]{3,20})?)\s*[:：]\s*(?P<v>\S.*)$')
R_CID = {'city', 'cidade', 'location', 'local', 'localidade', 'localizacao', 'origin', 'origem', 'hometown', 'from'}
R_UF = {'state', 'estado'}
R_PAIS = {'country', 'pais'}
R_EST = {'genre', 'genero', 'estilo', 'style', 'genres', 'generos', 'estilos'}
APRESENTA = re.compile(r'\b(banda|bandas?|band|formad[ao]|fundad[ao]|natural|naturais|oriund[ao]s?|quarteto|quinteto|trio|duo|dupla|projeto|project|one[- ]man|hailing|based|founded|formed|metal|hardcore|punk|grindcore)\b', re.I)
OUTRO = re.compile(r'gravad|mixad|masteriz|est[uú]dio|studio|record|mixed|master|show|festival|ao vivo|\blive\b|filmad|filmed|tour|turn[eê]|selo|label|produtor|produzid|produced|ingresso|abertura', re.I)
_maiusc = r"[A-ZÀ-Ý][\w'’]+(?:\s+(?:d[aeo]s?\s+|d['’])?[A-ZÀ-Ý][\w'’]+){0,5}"
COM_UF = re.compile(rf"\b(?:de|do|da|em|from|in|of)\s+({_maiusc})\s*[,/(–—-]\s*({'|'.join(ESTADOS)}|{'|'.join(sorted(ESTADOS.values(), key=len, reverse=True))})\b")
SEM_UF = re.compile(rf"\b(?:de|do|da|em|from|in)\s+(?:the city of\s+|cidade de\s+)?({_maiusc})(?=\s*(?:[,.;!()\n]|$|-|–|e\b|and\b|formed|formad|Bra[sz]il))")


def finais(nome):
    """'Black Metal de Belo Horizonte' -> também 'Belo Horizonte'."""
    ps = re.split(r'\s+(?=d[aeo]s?\s)', nome)
    return [re.sub(r'^d[aeo]s?\s+', '', ' '.join(ps[i:])) for i in range(len(ps))]


def extrair(texto, titulo=''):
    """Devolve um dicionário com cidade, uf, estilo e pais (este só quando não é o Brasil), do que der para confirmar."""
    lugares, r = set(), {}
    livre = []
    for linha in texto.split('\n'):
        m = ROTULO.match(linha)
        rot = {limpa(x) for x in m['r'].split('/')} if m else set()
        if not rot & (R_CID | R_UF | R_PAIS | R_EST):
            livre.append(linha)
        elif rot & R_PAIS:
            if not re.search(r'bra[sz]il|\bbr\b', m['v'], re.I) and not lugar(m['v']):
                r['pais'] = m['v'].strip()[:40]
        elif rot & R_EST:
            r.setdefault('estilo', m['v'].strip(' .')[:60])
        else:
            l = lugar(m['v'], bool(rot & R_UF))
            if l:
                lugares.add(l)
    if not lugares:
        for frase in re.split(r'(?<=[.!?])\s+|\n', '\n'.join(livre)):
            if not APRESENTA.search(frase) or OUTRO.search(frase):
                continue
            achou = False
            for c, u in COM_UF.findall(frase):
                u = uf_de(u)
                x = [y for f in finais(c) for y in CID.get(limpa(f), []) if y[1] == u]
                achou = True
                if x:
                    lugares.add((x[0][0], u))
            if not achou:
                for c in SEM_UF.findall(frase):
                    for f in finais(c):
                        l = (None, EST[limpa(f)]) if limpa(f) in EST and limpa(f) not in CID else cidade_so(f)
                        if l:
                            lugares.add(l)
                            break
    # "Santos" e "SP" juntos são o mesmo lugar
    ufs = {u for _, u in lugares}
    cids = {c for c, _ in lugares if c}
    if len(ufs) == 1 and len(cids) < 2:
        r['uf'] = ufs.pop()
        if cids:
            r['cidade'] = cids.pop()
    m = re.search(r'\[([^\]]+)\]\s*$', titulo)
    if 'estilo' not in r and m and re.search(r'metal|core|punk|doom|thrash|sludge|stoner|grind', m[1], re.I):
        r['estilo'] = m[1]
    return r


GRUPOS = ((r'thrash|groove|crossover', 'Thrash, groove e crossover'), (r'black|pagan', 'Black e pagan'),
          (r'grind|mince|gore|death(?!core)|doom', 'Death e doom'), (r'deathcore|metalcore|prog|nu metal|djent|sludge|post', 'Prog, moderno e experimental'),
          (r'hardcore|punk|crust', 'Hardcore e punk'), (r'stoner|hard rock|rock', 'Hard rock, stoner e rock'), (r'heavy|power|speed', 'Heavy e power'))


def aplicar(D, infos):
    """Completa as linhas da lista (só campos vazios) e devolve quantas mudaram. Vale para todos os discos da banda."""
    por_banda = {}
    for k, v in sorted(infos.items()):
        for c in ('cidade', 'uf', 'estilo'):
            if v.get(c) and not v.get('pais'):
                por_banda.setdefault(k.split('|')[0], {}).setdefault(c, v[c])
    n = 0
    for r in D:
        v, antes = por_banda.get(r[0]), list(r)
        if not v:
            continue
        if v.get('uf') and r[6] == NI:
            r[6] = v['uf']
        if v.get('cidade') and r[5] == NI and r[6] == v.get('uf'):
            r[5] = v['cidade']
        if v.get('estilo') and r[4] == NI:
            r[4] = v['estilo'].replace(', ', '/')
            r[4] = r[4][0].upper() + r[4][1:].lower()
            if r[3] == 'Não encontrado':
                r[3] = next((g for p, g in GRUPOS if re.search(p, r[4], re.I)), r[3])
        n += r != antes
    return n
