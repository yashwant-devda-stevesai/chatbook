import psycopg2, re
from django.conf import settings
import os, django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'chatbook_version4.settings')
django.setup()
conn = psycopg2.connect(settings.PSYCOPG2_CONNECTION_STRING)
cursor = conn.cursor()
cursor.execute('SELECT cmetadata->>''page'', document FROM public.langchain_pg_embedding WHERE cmetadata->>''filename'' = ''Concepts of physics 2''')
rows = cursor.fetchall()

mcq_pages = set()
answer_pages = set()

ans_pattern1 = re.compile(r'\b\d+\s*\.\s*\([a-d]\)', re.IGNORECASE)
ans_pattern2 = re.compile(r'\b\d+\s*\.\s*[a-d]\b', re.IGNORECASE)

ans_matches = []
for page, text in rows:
    if page is None: continue
    try: p = int(page)
    except: continue
    
    if text.lower().count('(a)') >= 2 and text.lower().count('(b)') >= 2:
        mcq_pages.add(p)
        
    found1 = ans_pattern1.findall(text)
    found2 = ans_pattern2.findall(text)
    
    if len(found1) >= 5 or len(found2) >= 5:
        answer_pages.add(p)
        ans_matches.append((p, text[:100], (found1 + found2)[:5]))

print(f'Total MCQ Pages: {len(mcq_pages)}')
print(f'Total Answer Pages: {len(answer_pages)}')
if answer_pages:
    print('Sample Answer Page:', list(answer_pages)[0])
    for match in ans_matches[:3]:
        print(f'Page {match[0]} Matches: {match[2]}')

dist = []
for ans_p in answer_pages:
    prev = [m for m in mcq_pages if m < ans_p]
    if prev:
        dist.append(ans_p - max(prev))
if dist:
    print(f'Average distance: {sum(dist)/len(dist)}')

