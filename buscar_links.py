"""Procura cada disco na busca oficial do YouTube e grava os links confirmados em links.json.

Uso: YOUTUBE_API_KEY=... python3 buscar_links.py [limite]
Aproveita as descrições que já leu para completar cidade, estado e estilo que faltam na lista (infos.py e infos.json).
Os campos gravados estão explicados em procurar(). Os campos "m" (playlist do álbum no YouTube Music), "s" (álbum no Spotify), "a" (banda no Spotify), "y" (canal no YouTube)
e "x" (esconde as buscas) são postos à mão.
buscas.json guarda o que já foi procurado; quem não foi achado é tentado de novo após 10 dias.
"""
import collections, datetime, json, os, re, sys, unicodedata, urllib.error, urllib.parse, urllib.request

import infos as I

API = 'https://www.googleapis.com/youtube/v3/'


class SemCota(Exception):
    pass


def nrm(s):
    s = unicodedata.normalize('NFKD', s.lower())
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return ' '.join(re.findall(r'\w+', s.replace("'", '').replace('’', '')))


def contem(texto, trecho):
    return bool(trecho) and f' {trecho} ' in f' {texto} '


def api(rota, **p):
    req = urllib.request.Request(API + rota + '?' + urllib.parse.urlencode(p),
                                 headers={'X-Goog-Api-Key': os.environ['YOUTUBE_API_KEY']})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        corpo = e.read().decode('utf8', 'replace')
        if e.code == 429 or 'quotaExceeded' in corpo or 'rateLimitExceeded' in corpo:
            raise SemCota()
        if e.code == 404:
            return {'items': []}
        try:
            msg = json.loads(corpo)['error']['message']
        except Exception:
            msg = corpo[:200]
        sys.exit(f'O YouTube recusou o pedido ({e.code}): {msg}')


def titulos(disco):
    """O nome do disco e, se houver, sem o que está entre parênteses."""
    return {t for t in (nrm(disco), nrm(re.sub(r'\([^)]*\)', '', disco))) if t}


def mesmo_canal(canal, banda):
    c = nrm(re.sub(r'\s+-\s+(Topic|Tema|Tópico)$', '', canal))
    nomes = [banda, 'banda ' + banda] + [banda + ' ' + x for x in (
        'official', 'oficial', 'band', 'br', 'brasil', 'brazil', 'metal', 'heavy metal', 'hm', 'thrash', 'death', 'black', 'doom', 'hardcore', 'hc', 'punk')]
    return c.replace(' ', '') in [x.replace(' ', '') for x in nomes]


def mesmo_disco(texto, ts):
    t = nrm(re.sub(r'^(Album|Álbum|EP|Single)\s+-\s+', '', texto))
    t2 = nrm(re.sub(r'\([^)]*\)', '', texto))
    # compara também sem "EP" e sem "parte 1" no fim
    corta = lambda x: re.sub(r'( ep| (pt|part|parte) (\d+|[iv]+))+$', '', x)
    return bool({t, t2} & ts) or corta(t) in {corta(x) for x in ts}


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def bandcamp(texto, banda, disco):
    """Link do Bandcamp citado numa descrição: a página do disco ou, se não houver, a da banda."""
    b = nrm(banda).replace(' ', '')
    slugs = {slug(t) for t in (disco, re.sub(r'\([^)]*\)', '', disco))} | {slug(t) for t in titulos(disco)}
    pagina = None
    for sub, resto in re.findall(r'(?:https?://)?([a-z0-9-]+)\.bandcamp\.com(/album/[\w%-]+)?', texto, re.I):
        sub = sub.lower()
        if resto and resto[7:].lower() in slugs:
            return f'https://{sub}.bandcamp.com{resto.lower()}'
        if len(b) > 3 and b in sub.replace('-', ''):
            pagina = pagina or f'https://{sub}.bandcamp.com/'
    return pagina


def procurar(banda, disco, info=None):
    """Gasta 1 busca. Devolve o que conseguiu confirmar:
    c = página da banda no YouTube Music (uma faixa oficial cita este disco)
    p = playlist do disco no canal da própria banda
    v = vídeo com o disco completo
    b = Bandcamp citado na descrição de um vídeo do disco ou da banda
    Se vier um dicionário em info, guarda nele cidade, estado e estilo citados nas descrições.
    """
    b, ts, a = nrm(banda), titulos(disco), {}
    b1 = nrm(banda.split(' & ')[0])  # em "Fulano & Banda", o canal costuma ser só do Fulano
    ids = [i['id']['videoId'] for i in api(
        'search', part='snippet', type='video', regionCode='BR', videoCategoryId=10, maxResults=50,
        publishedAfter='2025-11-01T00:00:00Z', q=f'{banda} {disco}')['items']]
    vids = api('videos', part='snippet', id=','.join(ids))['items'] if ids else []
    canais, textos, fichas, do_disco = [], [], [], set()
    for i in vids:
        s = i['snippet']
        t, canal, da_banda = nrm(s['title']), s['channelTitle'], mesmo_canal(s['channelTitle'], b) or mesmo_canal(s['channelTitle'], b1)
        if canal.endswith(' - Topic'):
            # descrição automática: "Provided to YouTube by ...", "Faixa · Banda", "Disco", ...
            ls = [x.strip() for x in s['description'].split('\n') if x.strip()]
            if 'c' not in a and da_banda and len(ls) > 2 and mesmo_disco(ls[2], ts):
                a['c'] = s['channelId']
            continue
        cita = b not in ts and any(contem(t, x) or contem(nrm(s['description']), x) for x in ts)
        if da_banda and cita:
            do_disco.add(s['channelId'])
        if (da_banda or contem(t, b)) and b not in ts and any(contem(t, x) for x in ts):
            fichas.append((s['description'], s['title']))
        if da_banda or contem(t, b):
            textos.append(s['description'])
        if da_banda and s['channelId'] not in canais:
            canais.append(s['channelId'])
        if 'v' not in a and re.search(r'\b(full|completo|complete)\b', t) and re.search(r'\b(album|disco|ep|demo)\b', t):
            # disco com o nome da banda: exige o canal dela ou o nome escrito duas vezes
            ok = da_banda or (t.count(b) > 1 if b in ts else contem(t, b))
            if ok and any(contem(t, x) for x in ts):
                a['v'] = i['id']
    bc = bandcamp('\n'.join(textos), banda, disco)
    if bc:
        a['b'] = bc
    for c in canais[:2]:
        for p in api('playlists', part='snippet,contentDetails', channelId=c, maxResults=50)['items']:
            if 'p' not in a and b not in ts and p['contentDetails']['itemCount'] > 2 and mesmo_disco(p['snippet']['title'], ts):
                a['p'] = p['id']
                do_disco.add(c)
    if info is not None:
        # o perfil só vale se o canal tem algo deste disco: o nome sozinho pode ser de outra banda
        info.update(juntar(fichas, [c for c in canais[:2] if c in do_disco]))
    return a


def juntar(fichas, canais):
    """Junta o que dizem as descrições dos vídeos do disco e o perfil da banda. Se discordarem de um campo, ele fica vazio."""
    achados = [I.extrair(d, t) for d, t in fichas]
    if canais:
        for i in api('channels', part='snippet', id=','.join(canais))['items']:
            x = I.extrair(i['snippet'].get('description', ''))
            if i['snippet'].get('country', 'BR') != 'BR':
                x.setdefault('pais', i['snippet']['country'])
            achados.append(x)
    r = {}
    for campo in ('uf', 'cidade', 'pais'):
        v = {x[campo] for x in achados if x.get(campo)}
        if len(v) == 1:
            r[campo] = v.pop()
    if 'uf' not in r:
        r.pop('cidade', None)
    est = [x['estilo'] for x in achados if x.get('estilo')]
    if est:
        r['estilo'] = est[0]
    return r


def ler(f):
    return json.load(open(f, encoding='utf8')) if os.path.exists(f) else {}


def gravar(f, d):
    json.dump(d, open(f, 'w', encoding='utf8'), ensure_ascii=False, indent=1, sort_keys=True)


def completar(D, h, i, infos):
    """Grava no site o que infos.json tem e a lista não tem, e refaz a tabela de estados do README."""
    n = I.aplicar(D, infos)
    if not n:
        return 0
    j = h.index('\n];', i)
    h = h[:i] + 'const D=[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in D) + h[j:]
    open('index.html', 'w', encoding='utf8').write(h)
    t = open('README.md', encoding='utf8').read()
    linhas = ''.join(f'| {k} | {c} |\n' for k, c in sorted(collections.Counter(x[6] for x in D).items(), key=lambda z: -z[1]))
    t = re.sub(r'(## Lançamentos por estado\n\n\|[^\n]+\n\|[^\n]+\n)(?:\|[^\n]+\n)+', lambda m: m[1] + linhas, t)
    open('README.md', 'w', encoding='utf8').write(t)
    return n


def main():
    limite = int(sys.argv[1]) if len(sys.argv) > 1 else 95
    if not os.environ.get('YOUTUBE_API_KEY'):
        sys.exit('Falta a chave: crie o segredo YOUTUBE_API_KEY em Settings > Secrets and variables > Actions.')
    h = open('index.html', encoding='utf8').read()
    i0 = h.index('const D=[')
    D = json.loads('[' + h[i0 + 9:h.index('\n];', i0)] + ']')
    links, feitas, infos = ler('links.json'), ler('buscas.json'), ler('infos.json')
    hoje = datetime.date.today()
    corte = (hoje - datetime.timedelta(days=10)).isoformat()
    fila = [r for r in sorted(D, key=lambda r: (r[0] + '|' + r[1] in feitas, -r[8]))
            if not ({'m', 'c', 'x'} & set(links.get(r[0] + '|' + r[1], {}))) and feitas.get(r[0] + '|' + r[1], '') < corte]
    cont = collections.Counter()
    velho = (hoje - datetime.timedelta(days=60)).isoformat()
    # sem estado (ou sem cidade) e ainda sem resposta nas descrições; quem não deu em nada volta depois de 60 dias
    sem_info = lambda r: I.NI in (r[5], r[6]) and infos.get(r[0] + '|' + r[1], {'visto': ''}).get('visto', '9') < velho

    def anotar(r, info):
        k = r[0] + '|' + r[1]
        infos[k] = {**info, 'visto': hoje.isoformat()} if 'uf' not in info else info
        if info:
            print('info', r[0], '-', r[1], info, '<- CONFERIR: pode não ser brasileira' if 'pais' in info else '')

    try:
        # quem já tem vídeo do disco: lê a descrição (não gasta busca)
        falta = [r for r in D if 'v' in links.get(r[0] + '|' + r[1], {}) and sem_info(r)]
        for n in range(0, len(falta), 50):
            lote = {links[r[0] + '|' + r[1]]['v']: r for r in falta[n:n + 50]}
            for i in api('videos', part='snippet', id=','.join(lote))['items']:
                info = juntar([(i['snippet']['description'], i['snippet']['title'])], [])
                if 'uf' in info or 'pais' in info:
                    anotar(lote[i['id']], info)
        # discos que já têm vídeo mas não têm Bandcamp: relê só as descrições (não gasta busca)
        falta = [r for r in D if 'v' in links.get(r[0] + '|' + r[1], {}) and 'b' not in links[r[0] + '|' + r[1]]]
        for n in range(0, len(falta), 50):
            lote = {links[r[0] + '|' + r[1]]['v']: r for r in falta[n:n + 50]}
            for i in api('videos', part='snippet', id=','.join(lote))['items']:
                r = lote[i['id']]
                bc = bandcamp(i['snippet']['description'], r[0], r[1])
                if bc:
                    links[r[0] + '|' + r[1]]['b'] = bc
                    print('b   ', r[0], '-', r[1], bc)
        for r in fila[:limite]:
            k = r[0] + '|' + r[1]
            info = {}
            a = procurar(r[0], r[1], info)
            if sem_info(r):
                anotar(r, info)
            feitas[k] = hoje.isoformat()
            if a:
                links[k] = {**a, **links.get(k, {})}
            cont['com link' if a else 'sem link'] += 1
            print(f'{"".join(sorted(a)) or "-":4} {r[0]} - {r[1]}  {a or ""}')
        # sobrou cota: procura só a origem de quem já tem link
        resto = [r for r in sorted(D, key=lambda r: -r[8]) if sem_info(r) and r not in fila]
        for r in resto[:max(0, limite - len(fila))]:
            info = {}
            procurar(r[0], r[1], info)
            anotar(r, info)
            cont['só origem'] += 1
    except SemCota:
        print('Acabou a cota de hoje. Continua na próxima vez.')
    finally:
        gravar('links.json', links)
        gravar('buscas.json', feitas)
        gravar('infos.json', infos)
        print('lançamentos completados na lista:', completar(D, h, i0, infos))
    print(dict(cont), '| faltam procurar:', len(fila) - cont['com link'] - cont['sem link'])


if __name__ == '__main__':
    main()
