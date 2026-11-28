import os
import asyncio
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
import discord

JST = timezone(timedelta(hours=9))
PERIOD = timedelta(hours=72)
LEAD = timedelta(seconds=10)
CHANNEL = 1576189760450334951
ROLES = [1576188702273835178, 1394573472428064769]

def fmt(d):
    return f'{d.year}/{d.month}/{d.day}({"月火水木金土日"[d.weekday()]}) {d:%H:%M:%S}'

def plan(now, base, owner):
    n = max(1, (now + LEAD - base) // PERIOD)
    due = base + n * PERIOD
    if now - (due - LEAD) > timedelta(hours=2):
        n += 1
        due += PERIOD
    other = 'NUD' if owner == 'Cat' else 'Cat'
    return due, (other if n % 2 else owner), (owner if n % 2 else other)

async def main():
    cfg = json.loads(Path(__file__).with_name('station.json').read_text(encoding='utf-8'))
    base = datetime.strptime(cfg['last_update'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=JST)
    owner = cfg['last_owner']
    if owner not in ('Cat', 'NUD'):
        raise ValueError('last_owner must be Cat or NUD')
    now = datetime.now(JST)
    due, current, other = plan(now, base, owner)
    target = due - LEAD
    if target - now > timedelta(minutes=35):
        print('次回通知：', fmt(target)); return
    client = discord.Client(intents=discord.Intents.none())
    async with client:
        await client.login(os.environ['DISCORD_TOKEN'])
        channel = await client.fetch_channel(CHANNEL)
        if not isinstance(channel, discord.TextChannel):
            raise RuntimeError('投稿先はテキストチャンネルにしてください')
        marker = f'更新日時：{fmt(due)}'
        async for msg in channel.history(limit=None, after=target - timedelta(minutes=1)):
            if msg.author.id == client.user.id and marker in msg.content:
                print('通知済み'); return
        await asyncio.sleep(max(0, (target - datetime.now(JST)).total_seconds()))
        mentions = ' '.join(f'<@&{r}>' for r in ROLES)
        request_to = 'NUDさんたちは' if current == 'NUD' else 'Catのみんなは'
        content = (f'{mentions}\n**📢 技術3ステーション更新のお知らせ**\n\n'
                   f'**今回は {current} の番です！**\n🔄 {other} → {current}\n{marker}\n'
                   f'**{other}は1ぺち**\n\n{request_to}、ステーションの更新をお願いします！\n\n'
                   f'次回：{fmt(due + PERIOD)}（{other}の番）')
        await channel.send(content, allowed_mentions=discord.AllowedMentions(everyone=False, users=False, roles=[discord.Object(id=r) for r in ROLES], replied_user=False))
        print('通知完了')

if __name__ == '__main__':
    asyncio.run(main())
