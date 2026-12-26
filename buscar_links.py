import json,os,urllib.request,urllib.parse,urllib.error
def api(rota,**p):
    q=urllib.request.Request('https://www.googleapis.com/youtube/v3/'+rota+'?'+urllib.parse.urlencode(p),headers={'X-Goog-Api-Key':os.environ['YOUTUBE_API_KEY']})
    try: return json.load(urllib.request.urlopen(q,timeout=30))
    except urllib.error.HTTPError as e: print('  ERRO',e.code,e.read().decode()[:150].replace('\n',' '));return {'items':[]}

for c in ('UCxyJh1VaUrSfBOo9sKI2oJA','UCR39GiATPbxAWNfRP9NFMAg','UCzK231tJ3_6ADJGUmMb6Vew'):
    it=api('playlistItems',part='snippet',playlistId='UU'+c[2:],maxResults=50)
    print('##',c,it.get('pageInfo'),it.get('nextPageToken'))
    for i in it['items'][:24]: print('  ',i['snippet']['resourceId']['videoId'],i['snippet']['title'][:40],'|',' / '.join(x for x in i['snippet']['description'].split(chr(10)) if x)[:230])
for q in ('"Hammurabi - Topic"','Hammurabi - Topic','Agona - Topic','Basta - Topic'):
    print('## canal',q)
    for i in api('search',part='snippet',type='channel',regionCode='BR',maxResults=10,q=q)['items']: print('  ',i['id']['channelId'],i['snippet']['title'])
for q in ('Hammurabi Empire thrash death metal','Agona O Além Ser','Basta Manual para Dias Estranhos'):
    print('## video',q)
    for i in api('search',part='snippet',type='video',regionCode='BR',maxResults=25,publishedAfter='2025-11-01T00:00:00Z',videoCategoryId='10',q=q)['items']: print('  ',i['id']['videoId'],i['snippet']['title'][:60],'|',i['snippet']['channelTitle'])
