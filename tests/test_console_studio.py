"""Studio reads and writes use an isolated workspace and screenshot-only device."""
from io import BytesIO
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from yys.console.api import create_app
from yys.console.history import append_queue_history, _run_summary
from yys.console.studio_devices import matrix
from yys.console.service import ConsoleService


@pytest.fixture
def studio(tmp_path):
    (tmp_path/'config.example.toml').write_text('schema_version = 1\n')
    (tmp_path/'a.toml').write_text('# 保留该注释\nschema_version = 0\n', encoding='utf8')
    (tmp_path/'b.toml').write_text('schema_version = 1\n')
    service = ConsoleService(tmp_path, start_scheduler=False)
    service.add_device({'id':'d', 'serial':'studio-one', 'config_file':'a.toml','accounts':{
        key: {'name':key,'server':'一区','role':key,'login_id':key,'channel':'官方','config_file':key+'.toml'}
        for key in ('a','b')},'confirm_account_switch':True})
    with TestClient(create_app(service, owns_service=True),client=('127.0.0.1',11001)) as client:
        yield client, service


def frame():
    picture = Image.new('RGB',(1280,720),'#c99265')
    picture.paste('#223c62',(200,50,300,200))
    out=BytesIO()
    picture.save(out,format='PNG')
    return out.getvalue()


def test_manual_skin_uses_exact_snapshot_and_isolates_accounts(studio):
    client, service = studio
    base='/api/devices/d/skin-profile'
    body={'label':'探索','box':[180,40,140,190],'threshold':.95,'captured_at':'new'}
    with patch.object(service,'get_screenshot_png',return_value=(frame(),'new')):
        assert client.put(base+'?account_id=a',json={**body,'captured_at':'old'}).status_code==400
        assert client.put(base+'?account_id=a',json=body).json()['labels']['探索']['box']==body['box']
        result=client.post(base+'/test-frame?account_id=a&label=探索').json()['items'][0]
        assert result['hit'] and result['score']==pytest.approx(1)
        assert client.get(base+'?account_id=b').json()=={'labels':{}}
        assert client.delete(base+'?account_id=a&label=探索').json()=={'labels':{}}


def test_replay_profile_ownership_webp_and_large_profile(studio):
    client,service=studio
    run_id='decaf001'
    root=service.workspace_dir/'.maaplus'/'runs'/run_id
    folder=root/'failures'/'example'
    (folder/'images').mkdir(parents=True)
    (folder/'images'/'01.png').write_bytes(frame())
    (folder/'summary.json').write_text('{}')
    (folder/'evidence.jsonl').write_text(json.dumps({'event':'controller.action','action':'tap','point':[12,34],'password':'example'}))
    (root/'profile.json').write_text(json.dumps({'latency':{'recognizer':{'foo':[3,1.5,2.3]}},'padding':'x'*19000,'anomalies':None}))
    (root/'run.jsonl').write_text('{}\n')
    append_queue_history(service.workspace_dir,{'id':'a','device_id':'d','run_id':run_id,'task':'mail'})
    assert _run_summary(root)['anomalies']==[]
    for path in ['replay-frames','replay-frame/0','profile']:
        assert client.get(f'/api/runs/{run_id}/{path}?device_id=other').status_code==404
    data=client.get(f'/api/runs/{run_id}/replay-frames?device_id=d').json()
    assert data['frames'][0]['events']==[{'event':'controller.action','action':'tap','point':[12,34]}]
    image=client.get(f'/api/runs/{run_id}/replay-frame/0?device_id=d')
    assert image.headers['content-type']=='image/webp' and Image.open(BytesIO(image.content)).size==(1280,720)
    assert client.get(f'/api/runs/{run_id}/replay-frame/1?device_id=d').status_code==404
    assert client.get(f'/api/runs/{run_id}/profile?device_id=d').json()['latency']['recognizer']['foo']==[3,1.5,2.3]


def test_migration_conflict_and_profile_templates_are_idempotent(studio):
    client,service=studio
    target={'device_id':'d','account_id':'a'}
    path=service.workspace_dir/'a.toml'
    prev=path.read_bytes()
    preview=client.post('/api/config/migrate',json=target).json()
    assert 'schema_version' in preview['diff'] and path.read_bytes()==prev
    commit=dict(target,dry_run=False,confirmed=True,revision=preview['revision'])
    path.write_bytes(prev+b'\n')
    assert client.post('/api/config/migrate',json=commit).status_code==400
    commit['revision']=client.post('/api/config/migrate',json=target).json()['revision']
    assert client.post('/api/config/migrate',json=commit).json()['saved']
    assert '保留该注释' in path.read_text('utf8') and (service.workspace_dir/'a.toml.bak').is_file()
    params={**target,'profile':'safe_probe'}
    for _ in range(2):
        pre=client.post('/api/config/profiles',json=params).json()
        out=client.post('/api/config/profiles',json={**params,'revision':pre['revision'],'confirmed':True,'dry_run':False})
        assert out.status_code==200 and out.json()['saved']
    assert len([p for p in service.list_presets() if p['id']==pre['plan']['id']])==1
    rules=[r for r in service.list_schedules()['rules'] if r['id']==pre['schedule']['id']]
    assert len(rules)==1 and not rules[0]['enabled'] and rules[0]['account_id']=='a'
    assert (service.workspace_dir/'b.toml').read_text()=='schema_version = 1\n'


def test_matrix_detects_cross_account_collisions(studio):
    _,svc=studio
    from datetime import datetime, timedelta
    first=datetime.now().astimezone()+timedelta(days=1)
    for key,task,offset in [('a','foster', 0),('b','barrier_card', 5)]:
        at=(first+timedelta(minutes=offset)).isoformat()
        svc.upsert_schedule({'device_id':'d','id':'test-'+key,'name':key,'kind':'once','run_at':at,
                             'target_type':'task','target_key':task,'account_id':key})
    data=matrix(svc)
    assert {r['account_id'] for r in data['accounts']}=={'a','b'}
    assert len(data['calendar'])==2 and all(r['conflict'] for r in data['calendar'])
