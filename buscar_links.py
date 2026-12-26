import json,os,urllib.request,urllib.parse,urllib.error
def api(rota,**p):
    q=urllib.request.Request('https://www.googleapis.com/youtube/v3/'+rota+'?'+urllib.parse.urlencode(p),headers={'X-Goog-Api-Key':os.environ['YOUTUBE_API_KEY']})
    try: return json.load(urllib.request.urlopen(q,timeout=30))
    except urllib.error.HTTPError as e: print('  ERRO',e.code,e.read().decode()[:150].replace('\n',' '));return {'items':[]}
print('PL', [ (i['snippet']['title'],i['snippet']['channelTitle'],i['snippet']['channelId']) for i in api('playlists',part='snippet',id='OLAK5uy_mnVBwTkVeM_0T_UxFm6eKCww20NIyVxAs')['items']])
def canal(c):
    for pg in api('playlists',part='snippet',channelId=c,maxResults=50)['items']: print('     lista',pg['id'],pg['snippet']['title'])
it=api('playlistItems',part='snippet',playlistId='OLAK5uy_mnVBwTkVeM_0T_UxFm6eKCww20NIyVxAs',maxResults=2)['items']
for i in it: print('  item',i['snippet']['title'],i['snippet'].get('videoOwnerChannelTitle'),i['snippet'].get('videoOwnerChannelId'))
if it: canal(it[0]['snippet'].get('videoOwnerChannelId'))
for q,t in (('Hammurabi Empire','video'),('Axty The Pain Made Me Who I Am','video'),('Andria Busic Life As it is','video'),('"Axty - Topic"','channel'),('Axty The Pain Made Me Who I Am album','playlist')):
    print('##',t,q);tc=set()
    for i in api('search',part='snippet',type=t,regionCode='BR',maxResults=25,q=q)['items']:
        s=i['snippet'];print('  ',list(i['id'].values())[1],'|',s['title'][:60],'|',s['channelTitle'],'|',s['publishedAt'][:10])
        if s['channelTitle'].endswith(' - Topic'): tc.add(s['channelId'])
    for c in list(tc)[:3]: print('   TOPIC',c);canal(c)
for v in api('videos',part='snippet,contentDetails',id='v0_E6zdV7p0,aHt6BO2rZaM,6uBbqSg7zu0')['items']: print('V',v['id'],v['snippet']['title'],'|',v['snippet']['channelTitle'],v['snippet']['publishedAt'][:10],v['contentDetails']['duration'])
