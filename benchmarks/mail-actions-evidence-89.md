# #89 residual: destructive/other mail-rule actions evidence

Date: 2026-12-11. Figure class: **stack-measured** (disposable GreenMail + pinned Paperless 3.5.1, synthetic EML only, separate stack run per action).

Harness: `benchmarks/mail_actions_check.py --action <action>`; mark-read was already proven by PR #163 (`benchmarks/imap_mail_rule_check.py`, 17/17 PASS) and is re-run here for a uniform per-action record. Full machine record: `benchmarks/mail-actions-evidence-89.json` plus per-action `benchmarks/mail-actions-89/<action>.json`.

## Summary

| Action | Code | Label | Verdict | Stored original | IMAP post-state |
|---|---|---|---|---|---|
| delete | 1 | Delete | PASS | byte-identical | folders={'INBOX': 0, 'Archive': 0} flags=[] |
| move | 2 | Move to specified folder | PASS | byte-identical | folders={'INBOX': 0, 'Archive': 1} flags=['\\Recent'] |
| flag | 4 | Flag the mail, don't process flagged mails | PASS | byte-identical | folders={'INBOX': 1, 'Archive': 0} flags=['\\Flagged'] |
| tag | 5 | Tag the mail with specified tag, don't process tagged mails | PASS | byte-identical | folders={'INBOX': 1, 'Archive': 0} flags=['synth89tag'] |
| mark-read | 3 | Mark as read, don't process read mails | PASS | byte-identical | folders={'INBOX': 1, 'Archive': 0} flags=['\\Seen'] |

Per-action commands (each exit 0, 14/14 checks):

- `python3 benchmarks/mail_actions_check.py --action delete`
- `python3 benchmarks/mail_actions_check.py --action move`
- `python3 benchmarks/mail_actions_check.py --action flag`
- `python3 benchmarks/mail_actions_check.py --action tag`
- `python3 benchmarks/mail_actions_check.py --action mark-read`

Observed semantics:

- **delete (1)**: after consumption the message is gone from every folder (INBOX=0, Archive=0): expunged, not merely \Deleted-flagged.
- **move (2)**: `action_parameter='Archive'`; INBOX=0, Archive=1 with BODY.PEEK[] hash identical to the pre-processing snapshot.
- **flag (4)**: retained in INBOX, byte-identical, flags gain `\Flagged`; second trigger creates no duplicate.
- **tag (5)**: retained in INBOX, byte-identical, custom IMAP keyword `synth89tag` present in flags; no duplicate on re-trigger.
- **mark-read (3)**: retained in INBOX, byte-identical, `\Seen`; re-confirms PR #163.

## delete: PASS

- Discovered action: field `action`=1 ('Delete')
- Rule payload keys: ['account', 'action', 'attachment_type', 'consumption_scope', 'folder', 'maximum_age', 'name']
- Synthetic attachment SHA-256: `c099e10588cf975390ffb2c15fe77665043cd8ecbd4c76b27ba48372f7c34557`
- Stored-original checksums: {'api_versions_checksum': 'c099e10588cf975390ffb2c15fe77665043cd8ecbd4c76b27ba48372f7c34557'}
- IMAP pre: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'df290cf388a474f6f3472f932b3bcb10d6edcaed2fb9225bf859fe54febd941f'}], 'Archive': []}
- IMAP post: {'INBOX': [], 'Archive': []}
- Teardown: down -v exit=0, leftover=[], ports_free={'paperless': True, 'smtp': True, 'imap': True, 'greenmail_api': True}

- [x] compose up -d: ntainer paperless-broker  Started
 Container paperless-db  Waiting
 Container paperless-broker  Waiting
 Container paperless-test-greenmail  Started
 Container paperless-broker  Healthy
 Container paperless-db  Healthy
 Container paperless-webserver  Starting
 Container paperless-webserver  Started
- [x] paperless login 200: 
- [x] createsuperuser exit 0: 
- [x] session login + CSRF: 
- [x] greenmail user created: HTTP 200 {'login': 'synth', 'email': 'synth@example.test'}
- [x] greenmail SMTP banner 220: 
- [x] IMAP CREATE Archive (move target): [b'CREATE completed.']
- [x] IMAP message present before processing: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'df290cf388a474f6f3472f932b3bcb10d6edcaed2fb9225bf859fe54febd941f'}], 'Archive': []}
- [x] mail account created via API: HTTP 201 {'id': 1, 'name': 'synth89-delete', 'imap_server': 'greenmail', 'imap_port': 3143, 'imap_security': 1, 'username': 'synth', 'password': '**********', 'character_set': 'utf-8', 'is_token': False, 'owner': 2, 'user_can_change': True, 'account_type': 1, 'expiration': None}
- [x] mail rule (delete) created via API: HTTP 201 {'id': 1, 'name': 'synth89-delete-rule', 'account': 1, 'enabled': True, 'folder': 'INBOX', 'filter_from': None, 'filter_to': None, 'filter_subject': None, 'filter_body': None, 'filter_attachment_filename_include': None, 'filter_attachment_filename_exclude': None, 'maximum_age': 30, 'action': 1, 'action_parameter': '', 'assign_title_from': 1, 'assign_tags': [], 'assign_correspondent_from': 1, 'assign_correspondent': None, 'assign_document_type': None, 'assign_owner_from_rule': True, 'order': 0, 'attachment_type': 1, 'consumption_scope': 1, 'pdf_layout': 0, 'owner': 2, 'user_can_change': True, 'stop_processing': False}
- [x] attachment consumed via IMAP mail rule: doc=1
- [x] stored original byte-identical (attachment sha256): {'api_versions_checksum': 'c099e10588cf975390ffb2c15fe77665043cd8ecbd4c76b27ba48372f7c34557'}
- [x] post-processing action semantics (delete: Delete): pre_messages=1 post_messages=0 post_folders={'INBOX': 0, 'Archive': 0}; delete: no message in any folder after processing (expunged)
- [x] second trigger N/A (source folder holds no copy): delete/move already removed the INBOX message

## move: PASS

- Discovered action: field `action`=2 ('Move to specified folder')
- Rule payload keys: ['account', 'action', 'action_parameter', 'attachment_type', 'consumption_scope', 'folder', 'maximum_age', 'name']
- Synthetic attachment SHA-256: `478520a4b4eed1d75482db7a3d93254bf57fa5d9b9176a17f42adf4f0d4c1c8e`
- Stored-original checksums: {'api_versions_checksum': '478520a4b4eed1d75482db7a3d93254bf57fa5d9b9176a17f42adf4f0d4c1c8e'}
- IMAP pre: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'c0bb2b63ee4aaf273d1a00be2189bd7c9f255b38a121a0fa168b0099f7103ad2'}], 'Archive': []}
- IMAP post: {'INBOX': [], 'Archive': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'c0bb2b63ee4aaf273d1a00be2189bd7c9f255b38a121a0fa168b0099f7103ad2'}]}
- Teardown: down -v exit=0, leftover=[], ports_free={'paperless': True, 'smtp': True, 'imap': True, 'greenmail_api': True}

- [x] compose up -d: ntainer paperless-broker  Started
 Container paperless-broker  Waiting
 Container paperless-db  Waiting
 Container paperless-test-greenmail  Started
 Container paperless-broker  Healthy
 Container paperless-db  Healthy
 Container paperless-webserver  Starting
 Container paperless-webserver  Started
- [x] paperless login 200: 
- [x] createsuperuser exit 0: 
- [x] session login + CSRF: 
- [x] greenmail user created: HTTP 200 {'login': 'synth', 'email': 'synth@example.test'}
- [x] greenmail SMTP banner 220: 
- [x] IMAP CREATE Archive (move target): [b'CREATE completed.']
- [x] IMAP message present before processing: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'c0bb2b63ee4aaf273d1a00be2189bd7c9f255b38a121a0fa168b0099f7103ad2'}], 'Archive': []}
- [x] mail account created via API: HTTP 201 {'id': 1, 'name': 'synth89-move', 'imap_server': 'greenmail', 'imap_port': 3143, 'imap_security': 1, 'username': 'synth', 'password': '**********', 'character_set': 'utf-8', 'is_token': False, 'owner': 2, 'user_can_change': True, 'account_type': 1, 'expiration': None}
- [x] mail rule (move) created via API: HTTP 201 {'id': 1, 'name': 'synth89-move-rule', 'account': 1, 'enabled': True, 'folder': 'INBOX', 'filter_from': None, 'filter_to': None, 'filter_subject': None, 'filter_body': None, 'filter_attachment_filename_include': None, 'filter_attachment_filename_exclude': None, 'maximum_age': 30, 'action': 2, 'action_parameter': 'Archive', 'assign_title_from': 1, 'assign_tags': [], 'assign_correspondent_from': 1, 'assign_correspondent': None, 'assign_document_type': None, 'assign_owner_from_rule': True, 'order': 0, 'attachment_type': 1, 'consumption_scope': 1, 'pdf_layout': 0, 'owner': 2, 'user_can_change': True, 'stop_processing': False}
- [x] attachment consumed via IMAP mail rule: doc=1
- [x] stored original byte-identical (attachment sha256): {'api_versions_checksum': '478520a4b4eed1d75482db7a3d93254bf57fa5d9b9176a17f42adf4f0d4c1c8e'}
- [x] post-processing action semantics (move: Move to specified folder): pre_messages=1 post_messages=1 post_folders={'INBOX': 0, 'Archive': 1}; move: found in ['Archive'] byte-identical
- [x] second trigger N/A (source folder holds no copy): delete/move already removed the INBOX message

## flag: PASS

- Discovered action: field `action`=4 ("Flag the mail, don't process flagged mails")
- Rule payload keys: ['account', 'action', 'attachment_type', 'consumption_scope', 'folder', 'maximum_age', 'name']
- Synthetic attachment SHA-256: `eef2e110c7aa37d1d10e09c34cda9575ee72ea6e39d519732986bbb8b64df3b8`
- Stored-original checksums: {'api_versions_checksum': 'eef2e110c7aa37d1d10e09c34cda9575ee72ea6e39d519732986bbb8b64df3b8'}
- IMAP pre: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'a71f125385aff4c750f9dbd71ba36bc9eb939767ea32405b19f85271b6e9f8d4'}], 'Archive': []}
- IMAP post: {'INBOX': [{'uid': '1', 'flags': '\\Flagged', 'sha256': 'a71f125385aff4c750f9dbd71ba36bc9eb939767ea32405b19f85271b6e9f8d4'}], 'Archive': []}
- Teardown: down -v exit=0, leftover=[], ports_free={'paperless': True, 'smtp': True, 'imap': True, 'greenmail_api': True}

- [x] compose up -d: Container paperless-db  Started
 Container paperless-db  Waiting
 Container paperless-broker  Waiting
 Container paperless-test-greenmail  Started
 Container paperless-broker  Healthy
 Container paperless-db  Healthy
 Container paperless-webserver  Starting
 Container paperless-webserver  Started
- [x] paperless login 200: 
- [x] createsuperuser exit 0: 
- [x] session login + CSRF: 
- [x] greenmail user created: HTTP 200 {'login': 'synth', 'email': 'synth@example.test'}
- [x] greenmail SMTP banner 220: 
- [x] IMAP CREATE Archive (move target): [b'CREATE completed.']
- [x] IMAP message present before processing: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'a71f125385aff4c750f9dbd71ba36bc9eb939767ea32405b19f85271b6e9f8d4'}], 'Archive': []}
- [x] mail account created via API: HTTP 201 {'id': 1, 'name': 'synth89-flag', 'imap_server': 'greenmail', 'imap_port': 3143, 'imap_security': 1, 'username': 'synth', 'password': '**********', 'character_set': 'utf-8', 'is_token': False, 'owner': 2, 'user_can_change': True, 'account_type': 1, 'expiration': None}
- [x] mail rule (flag) created via API: HTTP 201 {'id': 1, 'name': 'synth89-flag-rule', 'account': 1, 'enabled': True, 'folder': 'INBOX', 'filter_from': None, 'filter_to': None, 'filter_subject': None, 'filter_body': None, 'filter_attachment_filename_include': None, 'filter_attachment_filename_exclude': None, 'maximum_age': 30, 'action': 4, 'action_parameter': '', 'assign_title_from': 1, 'assign_tags': [], 'assign_correspondent_from': 1, 'assign_correspondent': None, 'assign_document_type': None, 'assign_owner_from_rule': True, 'order': 0, 'attachment_type': 1, 'consumption_scope': 1, 'pdf_layout': 0, 'owner': 2, 'user_can_change': True, 'stop_processing': False}
- [x] attachment consumed via IMAP mail rule: doc=1
- [x] stored original byte-identical (attachment sha256): {'api_versions_checksum': 'eef2e110c7aa37d1d10e09c34cda9575ee72ea6e39d519732986bbb8b64df3b8'}
- [x] post-processing action semantics (flag: Flag the mail, don't process flagged mails): pre_messages=1 post_messages=1 post_folders={'INBOX': 1, 'Archive': 0}; flag: retained message byte-identical and \Flagged
- [x] no duplicate on second trigger: matches=1

## tag: PASS

- Discovered action: field `action`=5 ("Tag the mail with specified tag, don't process tagged mails")
- Rule payload keys: ['account', 'action', 'action_parameter', 'attachment_type', 'consumption_scope', 'folder', 'maximum_age', 'name']
- Synthetic attachment SHA-256: `ccd1bf41a454fcace77b9f2bcfc702ead52c912375eb10badfa6d573fbc287ec`
- Stored-original checksums: {'api_versions_checksum': 'ccd1bf41a454fcace77b9f2bcfc702ead52c912375eb10badfa6d573fbc287ec'}
- IMAP pre: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'a228d84da29b51b83482dea5263aa997f8101cc05582f6946c2f3e2ad421a6fe'}], 'Archive': []}
- IMAP post: {'INBOX': [{'uid': '1', 'flags': 'synth89tag', 'sha256': 'a228d84da29b51b83482dea5263aa997f8101cc05582f6946c2f3e2ad421a6fe'}], 'Archive': []}
- Teardown: down -v exit=0, leftover=[], ports_free={'paperless': True, 'smtp': True, 'imap': True, 'greenmail_api': True}

- [x] compose up -d: Container paperless-db  Started
 Container paperless-db  Waiting
 Container paperless-broker  Waiting
 Container paperless-test-greenmail  Started
 Container paperless-db  Healthy
 Container paperless-broker  Healthy
 Container paperless-webserver  Starting
 Container paperless-webserver  Started
- [x] paperless login 200: 
- [x] createsuperuser exit 0: 
- [x] session login + CSRF: 
- [x] greenmail user created: HTTP 200 {'login': 'synth', 'email': 'synth@example.test'}
- [x] greenmail SMTP banner 220: 
- [x] IMAP CREATE Archive (move target): [b'CREATE completed.']
- [x] IMAP message present before processing: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'a228d84da29b51b83482dea5263aa997f8101cc05582f6946c2f3e2ad421a6fe'}], 'Archive': []}
- [x] mail account created via API: HTTP 201 {'id': 1, 'name': 'synth89-tag', 'imap_server': 'greenmail', 'imap_port': 3143, 'imap_security': 1, 'username': 'synth', 'password': '**********', 'character_set': 'utf-8', 'is_token': False, 'owner': 2, 'user_can_change': True, 'account_type': 1, 'expiration': None}
- [x] mail rule (tag) created via API: HTTP 201 {'id': 1, 'name': 'synth89-tag-rule', 'account': 1, 'enabled': True, 'folder': 'INBOX', 'filter_from': None, 'filter_to': None, 'filter_subject': None, 'filter_body': None, 'filter_attachment_filename_include': None, 'filter_attachment_filename_exclude': None, 'maximum_age': 30, 'action': 5, 'action_parameter': 'synth89tag', 'assign_title_from': 1, 'assign_tags': [], 'assign_correspondent_from': 1, 'assign_correspondent': None, 'assign_document_type': None, 'assign_owner_from_rule': True, 'order': 0, 'attachment_type': 1, 'consumption_scope': 1, 'pdf_layout': 0, 'owner': 2, 'user_can_change': True, 'stop_processing': False}
- [x] attachment consumed via IMAP mail rule: doc=1
- [x] stored original byte-identical (attachment sha256): {'api_versions_checksum': 'ccd1bf41a454fcace77b9f2bcfc702ead52c912375eb10badfa6d573fbc287ec'}
- [x] post-processing action semantics (tag: Tag the mail with specified tag, don't process tagged mails): pre_messages=1 post_messages=1 post_folders={'INBOX': 1, 'Archive': 0}; tag: retained message byte-identical with keyword 'synth89tag'
- [x] no duplicate on second trigger: matches=1

## mark-read: PASS

- Discovered action: field `action`=3 ("Mark as read, don't process read mails")
- Rule payload keys: ['account', 'action', 'attachment_type', 'consumption_scope', 'folder', 'maximum_age', 'name']
- Synthetic attachment SHA-256: `3f6951e3e469dd30d5e86f475c4a88c9cb93018d0d82f1878bed86d1e9c830c8`
- Stored-original checksums: {'api_versions_checksum': '3f6951e3e469dd30d5e86f475c4a88c9cb93018d0d82f1878bed86d1e9c830c8'}
- IMAP pre: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'd4815cba7d4b9830c8011e083b20acf04f2034aa62e701025122dda6817db2ed'}], 'Archive': []}
- IMAP post: {'INBOX': [{'uid': '1', 'flags': '\\Seen', 'sha256': 'd4815cba7d4b9830c8011e083b20acf04f2034aa62e701025122dda6817db2ed'}], 'Archive': []}
- Teardown: down -v exit=0, leftover=[], ports_free={'paperless': True, 'smtp': True, 'imap': True, 'greenmail_api': True}

- [x] compose up -d: ntainer paperless-broker  Started
 Container paperless-broker  Waiting
 Container paperless-db  Waiting
 Container paperless-test-greenmail  Started
 Container paperless-broker  Healthy
 Container paperless-db  Healthy
 Container paperless-webserver  Starting
 Container paperless-webserver  Started
- [x] paperless login 200: 
- [x] createsuperuser exit 0: 
- [x] session login + CSRF: 
- [x] greenmail user created: HTTP 200 {'login': 'synth', 'email': 'synth@example.test'}
- [x] greenmail SMTP banner 220: 
- [x] IMAP CREATE Archive (move target): [b'CREATE completed.']
- [x] IMAP message present before processing: {'INBOX': [{'uid': '1', 'flags': '\\Recent', 'sha256': 'd4815cba7d4b9830c8011e083b20acf04f2034aa62e701025122dda6817db2ed'}], 'Archive': []}
- [x] mail account created via API: HTTP 201 {'id': 1, 'name': 'synth89-mark-read', 'imap_server': 'greenmail', 'imap_port': 3143, 'imap_security': 1, 'username': 'synth', 'password': '**********', 'character_set': 'utf-8', 'is_token': False, 'owner': 2, 'user_can_change': True, 'account_type': 1, 'expiration': None}
- [x] mail rule (mark-read) created via API: HTTP 201 {'id': 1, 'name': 'synth89-mark-read-rule', 'account': 1, 'enabled': True, 'folder': 'INBOX', 'filter_from': None, 'filter_to': None, 'filter_subject': None, 'filter_body': None, 'filter_attachment_filename_include': None, 'filter_attachment_filename_exclude': None, 'maximum_age': 30, 'action': 3, 'action_parameter': '', 'assign_title_from': 1, 'assign_tags': [], 'assign_correspondent_from': 1, 'assign_correspondent': None, 'assign_document_type': None, 'assign_owner_from_rule': True, 'order': 0, 'attachment_type': 1, 'consumption_scope': 1, 'pdf_layout': 0, 'owner': 2, 'user_can_change': True, 'stop_processing': False}
- [x] attachment consumed via IMAP mail rule: doc=1
- [x] stored original byte-identical (attachment sha256): {'api_versions_checksum': '3f6951e3e469dd30d5e86f475c4a88c9cb93018d0d82f1878bed86d1e9c830c8'}
- [x] post-processing action semantics (mark-read: Mark as read, don't process read mails): pre_messages=1 post_messages=1 post_folders={'INBOX': 1, 'Archive': 0}; mark-read: retained message byte-identical and \Seen
- [x] no duplicate on second trigger: matches=1

## NOT VERIFIED / boundaries

- GreenMail disposable test server only; no live IMAP provider, TLS or OAuth2.
- UIDVANISH untagged responses are not captured by polling snapshots; expunge/move/delete are proven by folder listings + BODY.PEEK[] hashes before/after.
