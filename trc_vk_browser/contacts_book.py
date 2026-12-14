"""Local owner contact book and conservative recipient-choice policy.
Only explicit owner-confirmed numeric profiles are stored; no cookies or text.
Search details are not proof of account identity and never authorize sending.
"""
import datetime
import json
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit
from send_journal import Journal

PROFILE=re.compile(r'/id[1-9][0-9]{0,19}')
ROUTE=re.compile(r'https://(?:vk\.ru|vk\.com)/im/convo/[0-9]{1,20}(?:\?entrypoint=list_all)?')
# Candidate evidence may use VK's observed search route. Keep the persistent
# contact-book binding and live send route contracts unchanged.
CANDIDATE_ROUTE=re.compile(r'https://(?:vk\.ru|vk\.com)/im/convo/[0-9]{1,20}(?:\?entrypoint=(?:list_all|conversations_search))?')
def candidate_route(value):return isinstance(value,str) and CANDIDATE_ROUTE.fullmatch(value) is not None
AVATAR=re.compile(r'(?:[a-z0-9-]+\.)*(?:userapi\.com|vkuserphoto\.ru|vk-cdn\.net)')
def fail(error):return dict(ok=False,error=error,send_authorized=False)
def name(value):return isinstance(value,str) and 0<len(value)<=200 and value==' '.join(value.split()) and not any(ord(c)<32 for c in value)
def profile(value):return isinstance(value,str) and PROFILE.fullmatch(value) is not None
def route(value):return isinstance(value,str) and ROUTE.fullmatch(value) is not None
def avatar(value):
    if not isinstance(value,str) or len(value)>1500:return False
    try:
        u=urlsplit(value)
        return u.scheme=='https' and not u.username and not u.password and not u.fragment and not u.port and AVATAR.fullmatch(u.hostname or '') is not None
    except ValueError:return False
def time_value(value):
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?Z',value):return None
    try:return datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:return None
def resolve_candidates(data,label):
    if not isinstance(data,dict) or data.get('ok') is not True or data.get('scope')!='rendered_recipient_details_only' or data.get('complete') is not False or data.get('send_authorized') is not False:return fail('candidate_details_unverified')
    rows=data.get('candidates')
    if not isinstance(rows,list) or len(rows)>100:return fail('candidate_details_unverified')
    groups=[];seen={}
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'conversation','profile_path','dialog_url','avatar_url','last_message_at','visible'} or row['conversation']!=label or type(row['visible']) is not bool:return fail('candidate_details_unverified')
        for key,check in (('profile_path',profile),('dialog_url',candidate_route),('avatar_url',avatar),('last_message_at',lambda v:time_value(v) is not None)):
            if row[key] is not None and not check(row[key]):return fail('candidate_details_unverified')
        # Merge only the same verified numeric profile, with consistent routes.
        key=row['profile_path']
        if key and key in seen:
            prior=groups[seen[key]]
            if prior['dialog_url'] and row['dialog_url'] and urlsplit(prior['dialog_url']).path!=urlsplit(row['dialog_url']).path:return fail('conflicting_candidate_routes')
            if prior['last_message_at'] and row['last_message_at'] and prior['last_message_at']!=row['last_message_at']:return fail('conflicting_recency')
            for field in ('dialog_url','avatar_url','last_message_at'):
                prior[field]=prior[field] or row[field]
            prior['visible']=prior['visible'] or row['visible']
        else:
            if key:seen[key]=len(groups)
            groups.append(dict(row))
    preferred=None
    # A recent-dialog preference needs a comparable verified timestamp for
    # every distinct visible candidate, not just one observed date.
    if groups and all(g['visible'] and g['profile_path'] and g['dialog_url'] and time_value(g['last_message_at']) for g in groups):
        stamps=[time_value(g['last_message_at']) for g in groups]
        if stamps.count(max(stamps))==1:preferred=stamps.index(max(stamps))
    return dict(ok=True,scope='recipient_choices_only',candidates=groups,preferred_index=preferred,complete=False,send_authorized=False,identity_verified=False)
def contact_command(request,root=Path('/data/browser')):
    action=request.get('action') if isinstance(request,dict) else None
    fields={'action','owner_profile','alias'}
    if action=='owner_contact_save':fields|={'recipient_profile','conversation','dialog_url','confirmed'}
    if action not in ('owner_contact_save','owner_contact_lookup') or set(request)!=fields or not profile(request['owner_profile']) or not name(request['alias']):return fail('invalid_contact_request')
    if action=='owner_contact_save' and (request['confirmed'] is not True or not profile(request['recipient_profile']) or request['recipient_profile']==request['owner_profile'] or not name(request['conversation']) or not route(request['dialog_url'])):return fail('invalid_contact_confirmation')
    folder=Path(root)/'contacts-v1'
    dbpath=folder/'contacts.sqlite3'
    try:
        if action=='owner_contact_lookup' and not folder.exists():return fail('contact_not_found')
        folder.mkdir(mode=0o700,exist_ok=True)
        if not Journal._private(folder,True):return fail('unsafe_contact_storage')
        if not dbpath.exists():
            if action=='owner_contact_lookup':return fail('contact_not_found')
            try:os.close(os.open(dbpath,os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_WRONLY,0o600))
            except FileExistsError:pass
        if not Journal._private(dbpath):return fail('unsafe_contact_storage')
        with sqlite3.connect(dbpath,timeout=2) as db:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('CREATE TABLE IF NOT EXISTS contacts(owner TEXT NOT NULL,alias TEXT NOT NULL,recipient TEXT NOT NULL,conversation TEXT NOT NULL,route TEXT NOT NULL,PRIMARY KEY(owner,alias))')
            key=(request['owner_profile'],request['alias'].casefold())
            prior=db.execute('SELECT recipient,conversation,route FROM contacts WHERE owner=? AND alias=?',key).fetchone()
            if action=='owner_contact_save':
                value=(request['recipient_profile'],request['conversation'],request['dialog_url'])
                if prior and (prior[0]!=value[0] or urlsplit(prior[2]).path!=urlsplit(value[2]).path):return fail('contact_binding_conflict')
                db.execute('INSERT OR REPLACE INTO contacts VALUES(?,?,?,?,?)',key+value)
                prior=value
            if not prior:return fail('contact_not_found')
            return dict(ok=True,scope='owner_contact_book_only',owner_profile=key[0],alias=request['alias'],recipient_profile=prior[0],conversation=prior[1],dialog_url=prior[2],owner_confirmed_binding=True,live_identity_verified=False,send_authorized=False)
    except (OSError,sqlite3.Error,ValueError):return fail('contact_storage_unverified')
