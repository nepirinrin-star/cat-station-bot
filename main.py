import os, asyncio, json, re
from pathlib import Path
from datetime import datetime, timedelta, timezone
import discord
JST=timezone(timedelta(hours=9)); PERIOD=timedelta(hours=72); LEAD=timedelta(seconds=10)
CHANNEL=1576189760450334951; ROLES=[1576188702273835178,1394573472428064769]
NONE=discord.AllowedMentions.none()
def fmt(d): return f'{d.year}/{d.month}/{d.day}({"月火水木金土日"[d.weekday()]}) {d:%H:%M:%S}'
def parse(s): return datetime.strptime(s.replace('/','-'),'%Y-%m-%d %H:%M:%S').replace(tzinfo=JST)
def plan(now,base,owner):
    n=max(1,(now+LEAD-base)//PERIOD)
    due=base+n*PERIOD
    if now-(due-LEAD)>timedelta(hours=2): n+=1; due+=PERIOD
    other='NUD' if owner=='Cat' else 'Cat'
    return due,other if n%2 else owner,owner if n%2 else other
async def main():
    cfg=json.loads(Path(__file__).with_name('station.json').read_text(encoding='utf-8'))
    base=parse(cfg['last_update']); owner=cfg['last_owner']
    client=discord.Client(intents=discord.Intents.none())
    async with client:
        await client.login(os.environ['DISCORD_TOKEN']); ch=await client.fetch_channel(CHANNEL)
        if not isinstance(ch,discord.TextChannel): raise RuntimeError('テキストチャンネルを指定してください')
        async def send(s, mentions=NONE): return await ch.send(s,allowed_mentions=mentions)
        async def scan():
            nonlocal base,owner
            # Botの確認返信を永続状態として使用。履歴を削除しないこと。
            messages=[]; checkpoint=0
            async for m in ch.history(limit=None):
                if m.author.id==client.user.id and m.content.startswith('ステ管理記録 '):
                    state=json.loads(m.content.split('\n',1)[0].removeprefix('ステ管理記録 ')); checkpoint=int(state['id']); base=parse(state['base']); owner=state['owner']; break
                messages.append(m)
            for m in reversed(messages):
                if m.id<=checkpoint or m.author.bot or not m.content.startswith(('!ステ更新','!ステ確認','!ステテスト')): continue
                member=await ch.guild.fetch_member(m.author.id)
                if not any(r.id in ROLES for r in member.roles): continue
                cmd=m.content.strip(); response=''; test=False
                if cmd.startswith('!ステ更新'):
                    match=re.fullmatch(r'!ステ更新\s+(\d{4}[-/]\d{1,2}[-/]\d{1,2} \d{1,2}:\d{2}:\d{2})\s+(Cat|NUD)',cmd)
                    try:
                        if not match: raise ValueError()
                        b=parse(match[1]); o=match[2]
                        if b>datetime.now(JST): raise ValueError()
                        base,owner=b,o; response='✅ 更新日時を変更しました！'
                    except ValueError: response='⚠️ 実際の過去の更新日時を入力してください。例：!ステ更新 2026/11/28 10:11:19 Cat'
                elif cmd=='!ステ確認': response='📅 現在の更新予定'
                elif cmd=='!ステテスト': response='🧪 テスト通知を実行します'; test=True
                else: continue
                due,c,o=plan(datetime.now(JST),base,owner)
                state=json.dumps({'id':str(m.id),'base':base.strftime('%Y-%m-%d %H:%M:%S'),'owner':owner},separators=(',',':'))
                await send(f'ステ管理記録 {state}\n{response}\n最終更新：{fmt(base)}（{owner}）\n次回更新：{fmt(due)}（{c}）\n次回通知：{fmt(due-LEAD)}')
                if test: await notice(due,c,o,True)
        async def notice(due,c,o,test=False):
            marker=f'更新日時：{fmt(due)}'; prefix='🧪 テスト通知（メンションなし）' if test else ' '.join(f'<@&{r}>' for r in ROLES)
            if not test:
                async for m in ch.history(limit=None,after=due-timedelta(hours=2)):
                    if m.author.id==client.user.id and m.content.startswith('<@&') and marker in m.content: return
            who='NUDさんたちは' if c=='NUD' else 'Catのみんなは'
            await send(f'{prefix}\n**📢 技術3ステーション更新のお知らせ**\n\n**今回は {c} の番です！**\n🔄 {o} → {c}\n{marker}\n**{o}は1ぺち**\n\n{who}、ステーションの更新をお願いします！\n\n次回：{fmt(due+PERIOD)}（{o}の番）',NONE if test else discord.AllowedMentions(everyone=False,users=False,roles=[discord.Object(id=r) for r in ROLES],replied_user=False))
        await scan()
        due,c,o=plan(datetime.now(JST),base,owner)
        if os.getenv('TEST_POST')=='true': await notice(due,c,o,True); return
        deadline=datetime.now(JST)+timedelta(minutes=35)
        while True:
            now=datetime.now(JST); due,c,o=plan(now,base,owner); target=due-LEAD
            print('次回通知：',fmt(target),flush=True)
            if target>deadline: return
            if target<=now: await notice(due,c,o); return
            await asyncio.sleep(min(30,max(0,(target-now).total_seconds())))
            await scan()
if __name__=='__main__': asyncio.run(main())
