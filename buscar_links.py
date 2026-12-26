"""Procura cada disco na busca oficial do YouTube e grava os links confirmados em links.json.

Uso: YOUTUBE_API_KEY=... python3 buscar_links.py [limite]
Grava "m" (playlist do álbum no YouTube Music) ou "v" (vídeo com o disco completo).
buscas.json guarda o que já foi procurado; quem não foi achado é tentado de novo após 30 dias.
"""
import collections, datetime, json, os, re, sys, unicodedata, urllib.error, urllib.parse, urllib.request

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
    return c == banda or c in (banda + ' official', banda + ' oficial', banda + ' band', 'banda ' + banda)


def dono(lista, banda):
    """A maioria das faixas da playlist é do canal da própria banda?"""
    it = api('playlistItems', part='snippet', playlistId=lista, maxResults=50)['items']
    n = sum(mesmo_canal(i['snippet'].get('videoOwnerChannelTitle', ''), banda) for i in it)
    return bool(it) and n * 2 > len(it)


def procurar(banda, disco):
    b, ts = nrm(banda), titulos(disco)
    its = api('search', part='snippet', type='playlist,video', regionCode='BR', maxResults=25,
              q=f'{banda} {disco}')['items']
    for i in its:
        pid = i['id'].get('playlistId', '')
        t = re.sub(r'^(Album|Álbum|EP|Single)\s+-\s+', '', unescape(i['snippet']['title']))
        if pid.startswith('OLAK5uy_') and nrm(t) in ts and dono(pid, b):
            return {'m': pid}
    for i in its:
        vid, s = i['id'].get('videoId'), i['snippet']
        t = nrm(unescape(s['title']))
        if not vid or not re.search(r'\b(full|completo|complete)\b', t):
            continue
        banda_ok = contem(t, b) or mesmo_canal(unescape(s['channelTitle']), b)
        # disco homônimo: o nome precisa aparecer duas vezes, ou o canal ser da banda
        if b in ts:
            banda_ok = mesmo_canal(unescape(s['channelTitle']), b) or t.count(b) > 1
        if banda_ok and any(contem(t, x) for x in ts):
            return {'v': vid}
    return None


def unescape(s):
    import html
    return html.unescape(s)


def ler(f):
    return json.load(open(f, encoding='utf8')) if os.path.exists(f) else {}


def gravar(f, d):
    json.dump(d, open(f, 'w', encoding='utf8'), ensure_ascii=False, indent=1, sort_keys=True)


def main():
    limite = int(sys.argv[1]) if len(sys.argv) > 1 else 95
    if not os.environ.get('YOUTUBE_API_KEY'):
        sys.exit('Falta a chave: crie o segredo YOUTUBE_API_KEY em Settings > Secrets and variables > Actions.')
    h = open('index.html', encoding='utf8').read()
    i = h.index('const D=[')
    D = json.loads('[' + h[i + 9:h.index('\n];', i)] + ']')
    links, feitas = ler('links.json'), ler('buscas.json')
    hoje = datetime.date.today()
    corte = (hoje - datetime.timedelta(days=30)).isoformat()
    fila = [r for r in sorted(D, key=lambda r: -r[8])
            if not ({'m', 'v'} & set(links.get(r[0] + '|' + r[1], {}))) and feitas.get(r[0] + '|' + r[1], '') < corte]
    cont = collections.Counter()
    try:
        for r in fila[:limite]:
            k = r[0] + '|' + r[1]
            a = procurar(r[0], r[1])
            feitas[k] = hoje.isoformat()
            if a:
                links.setdefault(k, {}).update(a)
            tipo = 'álbum' if a and 'm' in a else 'vídeo' if a else 'não achei'
            cont[tipo] += 1
            print(f'{tipo:10} {r[0]} - {r[1]}  {list(a.values())[0] if a else ""}')
    except SemCota:
        print('Acabou a cota de hoje. Continua na próxima vez.')
    finally:
        gravar('links.json', links)
        gravar('buscas.json', feitas)
    print(dict(cont), '| faltam procurar:', len(fila) - sum(cont.values()))


if __name__ == '__main__':
    main()
