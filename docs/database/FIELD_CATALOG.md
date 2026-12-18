# 当前数据库字段目录

结构基线日期：2026-12-18。本目录列出202张ORM业务／框架表；另1张django_migrations为框架迁移日志。

字段类型、可空、SQL约束及索引来自数据库只读结构核对；模型映射来自同版本已运行应用。没有读取任何业务行、密码、配置值或字段默认值。

PK=主键；UK=单列唯一；FK=外键；NULL=可空。复合唯一、条件唯一和排斥约束另列，不用单列UK代替。

## adc_account_identity_event

模型：`accounts.AccountIdentityEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| identity_id | bigint | FK | 是 | `adc_external_identity.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_account_identity_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_account_identity_event_pkey`：`PRIMARY KEY (id)`。
- `adc_account_identity_event_user_id_9158966b_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_account_identity_identity_id_16cf1641_fk_adc_exter`：`FOREIGN KEY (identity_id) REFERENCES adc_external_identity(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_account_identity_event_identity_id_16cf1641`：`CREATE INDEX adc_account_identity_event_identity_id_16cf1641 ON public.adc_account_identity_event USING btree (identity_id)`。
- `adc_account_identity_event_operation_id_key`：`CREATE UNIQUE INDEX adc_account_identity_event_operation_id_key ON public.adc_account_identity_event USING btree (operation_id)`。
- `adc_account_identity_event_pkey`：`CREATE UNIQUE INDEX adc_account_identity_event_pkey ON public.adc_account_identity_event USING btree (id)`。
- `adc_account_identity_event_user_id_9158966b`：`CREATE INDEX adc_account_identity_event_user_id_9158966b ON public.adc_account_identity_event USING btree (user_id)`。

跨表及历史触发器：

- `account_identity_history`：`CREATE TRIGGER account_identity_history BEFORE DELETE OR UPDATE ON public.adc_account_identity_event FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_account_phone

模型：`accounts.AccountPhone`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | UK / FK | 否 | `adc_user.id` |
| phone | character varying(32) | — | 否 | — |
| source | character varying(24) | — | 否 | — |
| revision | integer | — | 否 | — |
| verified_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `account_phone_known_source`：`CHECK (((source)::text = ANY ((ARRAY['LOCAL_SIMULATION'::character varying, 'WECHAT_PHONE'::character varying, 'SMS_VERIFIED'::character varying, 'DEMO_SMS'::character varying])::text[])))`。
- `adc_account_phone_pkey`：`PRIMARY KEY (id)`。
- `adc_account_phone_revision_check`：`CHECK ((revision >= 0))`。
- `adc_account_phone_user_id_fc9bca8d_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_account_phone_user_id_key`：`UNIQUE (user_id)`。

索引（含条件唯一索引）：

- `adc_account_phone_pkey`：`CREATE UNIQUE INDEX adc_account_phone_pkey ON public.adc_account_phone USING btree (id)`。
- `adc_account_phone_user_id_key`：`CREATE UNIQUE INDEX adc_account_phone_user_id_key ON public.adc_account_phone USING btree (user_id)`。

跨表及历史触发器：


## adc_advance_allocation

模型：`finance.AdvanceAllocation`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| receipt_id | bigint | FK | 否 | `adc_cash_entry.id` |
| operation_id | uuid | UK | 否 | — |
| state | character varying(12) | — | 否 | — |
| total | numeric(16,2) | — | 否 | — |
| available_at_request | numeric(16,2) | — | 否 | — |
| basis | character varying(500) | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| review_operation_id | uuid | UK | 是 | — |

数据库约束：

- `adc_advance_allocation_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_advance_allocation_pkey`：`PRIMARY KEY (id)`。
- `adc_advance_allocation_prepared_by_id_707e1a9b_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocation_receipt_id_d9fe4dc8_fk_adc_cash_entry_id`：`FOREIGN KEY (receipt_id) REFERENCES adc_cash_entry(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocation_review_operation_id_key`：`UNIQUE (review_operation_id)`。
- `adc_advance_allocation_reviewed_by_id_5701a986_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `advance_alloc_independent`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `advance_alloc_request_amount`：`CHECK (((total > (0)::numeric) AND (total <= available_at_request)))`。
- `advance_alloc_review_metadata`：`CHECK ((((review_operation_id IS NULL) AND ((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((review_operation_id IS NOT NULL) AND (reviewed_at >= prepared_at) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['POSTED'::character varying, 'REJECTED'::character varying])::text[])) AND (reviewed_at IS NOT NULL) AND (NOT ((review_reason)::text = ''::text)))))`。
- `advance_allocation_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_advance_allocation_operation_id_key`：`CREATE UNIQUE INDEX adc_advance_allocation_operation_id_key ON public.adc_advance_allocation USING btree (operation_id)`。
- `adc_advance_allocation_pkey`：`CREATE UNIQUE INDEX adc_advance_allocation_pkey ON public.adc_advance_allocation USING btree (id)`。
- `adc_advance_allocation_prepared_by_id_707e1a9b`：`CREATE INDEX adc_advance_allocation_prepared_by_id_707e1a9b ON public.adc_advance_allocation USING btree (prepared_by_id)`。
- `adc_advance_allocation_receipt_id_d9fe4dc8`：`CREATE INDEX adc_advance_allocation_receipt_id_d9fe4dc8 ON public.adc_advance_allocation USING btree (receipt_id)`。
- `adc_advance_allocation_review_operation_id_key`：`CREATE UNIQUE INDEX adc_advance_allocation_review_operation_id_key ON public.adc_advance_allocation USING btree (review_operation_id)`。
- `adc_advance_allocation_reviewed_by_id_5701a986`：`CREATE INDEX adc_advance_allocation_reviewed_by_id_5701a986 ON public.adc_advance_allocation USING btree (reviewed_by_id)`。
- `advance_alloc_queue_idx`：`CREATE INDEX advance_alloc_queue_idx ON public.adc_advance_allocation USING btree (state, id DESC)`。
- `advance_alloc_receipt_idx`：`CREATE INDEX advance_alloc_receipt_idx ON public.adc_advance_allocation USING btree (receipt_id, state)`。

跨表及历史触发器：

- `advance_allocation_complete`：`CREATE CONSTRAINT TRIGGER advance_allocation_complete AFTER INSERT ON public.adc_advance_allocation DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_advance_allocation_complete()`。
- `advance_allocation_history`：`CREATE TRIGGER advance_allocation_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_advance_allocation FOR EACH ROW EXECUTE FUNCTION adc_advance_allocation_history()`。

## adc_advance_allocation_line

模型：`finance.AdvanceAllocationLine`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| allocation_id | bigint | FK | 否 | `adc_advance_allocation.id` |
| invoice_id | bigint | FK | 否 | `adc_invoice.id` |
| record_version_id | bigint | FK | 否 | `adc_visit_record_version.id` |
| amount | numeric(16,2) | — | 否 | — |
| responsibility | numeric(16,2) | — | 否 | — |
| due_at_request | numeric(16,2) | — | 否 | — |

数据库约束：

- `adc_advance_allocati_allocation_id_4866f623_fk_adc_advan`：`FOREIGN KEY (allocation_id) REFERENCES adc_advance_allocation(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocati_invoice_id_8a7a3981_fk_adc_invoi`：`FOREIGN KEY (invoice_id) REFERENCES adc_invoice(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocati_record_version_id_c3b1de0a_fk_adc_visit`：`FOREIGN KEY (record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocation_line_pkey`：`PRIMARY KEY (id)`。
- `advance_alloc_line_amount`：`CHECK (((amount > (0)::numeric) AND (amount <= due_at_request) AND (due_at_request <= responsibility)))`。
- `advance_alloc_once_per_bill`：`UNIQUE (allocation_id, invoice_id)`。

索引（含条件唯一索引）：

- `adc_advance_allocation_line_allocation_id_4866f623`：`CREATE INDEX adc_advance_allocation_line_allocation_id_4866f623 ON public.adc_advance_allocation_line USING btree (allocation_id)`。
- `adc_advance_allocation_line_invoice_id_8a7a3981`：`CREATE INDEX adc_advance_allocation_line_invoice_id_8a7a3981 ON public.adc_advance_allocation_line USING btree (invoice_id)`。
- `adc_advance_allocation_line_pkey`：`CREATE UNIQUE INDEX adc_advance_allocation_line_pkey ON public.adc_advance_allocation_line USING btree (id)`。
- `adc_advance_allocation_line_record_version_id_c3b1de0a`：`CREATE INDEX adc_advance_allocation_line_record_version_id_c3b1de0a ON public.adc_advance_allocation_line USING btree (record_version_id)`。
- `advance_alloc_once_per_bill`：`CREATE UNIQUE INDEX advance_alloc_once_per_bill ON public.adc_advance_allocation_line USING btree (allocation_id, invoice_id)`。

跨表及历史触发器：

- `advance_allocation_line_history`：`CREATE TRIGGER advance_allocation_line_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_advance_allocation_line FOR EACH ROW EXECUTE FUNCTION adc_advance_allocation_line_history()`。

## adc_advance_allocation_reversal

模型：`finance.AdvanceAllocationReversal`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| line_id | bigint | FK | 否 | `adc_advance_allocation_line.id` |
| operation_id | uuid | UK | 否 | — |
| state | character varying(12) | — | 否 | — |
| basis | character varying(500) | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| review_operation_id | uuid | UK | 是 | — |

数据库约束：

- `adc_advance_allocati_line_id_03d1c0a5_fk_adc_advan`：`FOREIGN KEY (line_id) REFERENCES adc_advance_allocation_line(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocati_prepared_by_id_52317cf1_fk_adc_user_`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocati_reviewed_by_id_c2c61432_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_advance_allocation_reversal_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_advance_allocation_reversal_pkey`：`PRIMARY KEY (id)`。
- `adc_advance_allocation_reversal_review_operation_id_key`：`UNIQUE (review_operation_id)`。
- `advance_reverse_independent`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `advance_reverse_review_metadata`：`CHECK ((((review_operation_id IS NULL) AND ((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((review_operation_id IS NOT NULL) AND (reviewed_at >= prepared_at) AND (reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['POSTED'::character varying, 'REJECTED'::character varying])::text[])) AND (reviewed_at IS NOT NULL) AND (NOT ((review_reason)::text = ''::text)))))`。

索引（含条件唯一索引）：

- `adc_advance_allocation_reversal_line_id_03d1c0a5`：`CREATE INDEX adc_advance_allocation_reversal_line_id_03d1c0a5 ON public.adc_advance_allocation_reversal USING btree (line_id)`。
- `adc_advance_allocation_reversal_operation_id_key`：`CREATE UNIQUE INDEX adc_advance_allocation_reversal_operation_id_key ON public.adc_advance_allocation_reversal USING btree (operation_id)`。
- `adc_advance_allocation_reversal_pkey`：`CREATE UNIQUE INDEX adc_advance_allocation_reversal_pkey ON public.adc_advance_allocation_reversal USING btree (id)`。
- `adc_advance_allocation_reversal_prepared_by_id_52317cf1`：`CREATE INDEX adc_advance_allocation_reversal_prepared_by_id_52317cf1 ON public.adc_advance_allocation_reversal USING btree (prepared_by_id)`。
- `adc_advance_allocation_reversal_review_operation_id_key`：`CREATE UNIQUE INDEX adc_advance_allocation_reversal_review_operation_id_key ON public.adc_advance_allocation_reversal USING btree (review_operation_id)`。
- `adc_advance_allocation_reversal_reviewed_by_id_c2c61432`：`CREATE INDEX adc_advance_allocation_reversal_reviewed_by_id_c2c61432 ON public.adc_advance_allocation_reversal USING btree (reviewed_by_id)`。
- `advance_reverse_one_live_line`：`CREATE UNIQUE INDEX advance_reverse_one_live_line ON public.adc_advance_allocation_reversal USING btree (line_id) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'POSTED'::character varying])::text[]))`。
- `advance_reverse_queue_idx`：`CREATE INDEX advance_reverse_queue_idx ON public.adc_advance_allocation_reversal USING btree (state, id DESC)`。

跨表及历史触发器：

- `advance_reversal_history`：`CREATE TRIGGER advance_reversal_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_advance_allocation_reversal FOR EACH ROW EXECUTE FUNCTION adc_advance_reversal_history()`。

## adc_ai_usage_bucket

模型：`assistants.UsageBucket`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| key | character varying(100) | UK | 否 | — |
| used | integer | — | 否 | — |

数据库约束：

- `adc_ai_usage_bucket_key_key`：`UNIQUE (key)`。
- `adc_ai_usage_bucket_pkey`：`PRIMARY KEY (id)`。
- `adc_ai_usage_bucket_used_check`：`CHECK ((used >= 0))`。

索引（含条件唯一索引）：

- `adc_ai_usage_bucket_key_d220a79a_like`：`CREATE INDEX adc_ai_usage_bucket_key_d220a79a_like ON public.adc_ai_usage_bucket USING btree (key varchar_pattern_ops)`。
- `adc_ai_usage_bucket_key_key`：`CREATE UNIQUE INDEX adc_ai_usage_bucket_key_key ON public.adc_ai_usage_bucket USING btree (key)`。
- `adc_ai_usage_bucket_pkey`：`CREATE UNIQUE INDEX adc_ai_usage_bucket_pkey ON public.adc_ai_usage_bucket USING btree (id)`。

跨表及历史触发器：


## adc_allergy

模型：`registry.Allergy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| code | character varying(24) | UK | 否 | — |
| name | character varying(120) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_allergy_code_key`：`UNIQUE (code)`。
- `adc_allergy_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_allergy_code_88ac287b_like`：`CREATE INDEX adc_allergy_code_88ac287b_like ON public.adc_allergy USING btree (code varchar_pattern_ops)`。
- `adc_allergy_code_key`：`CREATE UNIQUE INDEX adc_allergy_code_key ON public.adc_allergy USING btree (code)`。
- `adc_allergy_pkey`：`CREATE UNIQUE INDEX adc_allergy_pkey ON public.adc_allergy USING btree (id)`。

跨表及历史触发器：


## adc_appointment_action_event

模型：`operations.AppointmentActionEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| followup_id | bigint | FK | 是 | `adc_cancellation_followup.id` |
| improvement_id | bigint | FK | 是 | `adc_appointment_improvement.id` |
| operation_id | uuid | UK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| action | character varying(16) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_appointment_acti_followup_id_725fe406_fk_adc_cance`：`FOREIGN KEY (followup_id) REFERENCES adc_cancellation_followup(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_acti_improvement_id_8a168f3c_fk_adc_appoi`：`FOREIGN KEY (improvement_id) REFERENCES adc_appointment_improvement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_action_event_actor_id_991de65f_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_action_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_appointment_action_event_pkey`：`PRIMARY KEY (id)`。
- `appointment_event_one_owner`：`CHECK ((((followup_id IS NOT NULL) AND (improvement_id IS NULL)) OR ((followup_id IS NULL) AND (improvement_id IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_appointment_action_event_actor_id_991de65f`：`CREATE INDEX adc_appointment_action_event_actor_id_991de65f ON public.adc_appointment_action_event USING btree (actor_id)`。
- `adc_appointment_action_event_followup_id_725fe406`：`CREATE INDEX adc_appointment_action_event_followup_id_725fe406 ON public.adc_appointment_action_event USING btree (followup_id)`。
- `adc_appointment_action_event_improvement_id_8a168f3c`：`CREATE INDEX adc_appointment_action_event_improvement_id_8a168f3c ON public.adc_appointment_action_event USING btree (improvement_id)`。
- `adc_appointment_action_event_operation_id_key`：`CREATE UNIQUE INDEX adc_appointment_action_event_operation_id_key ON public.adc_appointment_action_event USING btree (operation_id)`。
- `adc_appointment_action_event_pkey`：`CREATE UNIQUE INDEX adc_appointment_action_event_pkey ON public.adc_appointment_action_event USING btree (id)`。

跨表及历史触发器：

- `appointment_history_immutable`：`CREATE TRIGGER appointment_history_immutable BEFORE DELETE OR UPDATE ON public.adc_appointment_action_event FOR EACH ROW EXECUTE FUNCTION adc_appointment_history_immutable()`。

## adc_appointment_improvement

模型：`operations.AppointmentImprovement`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| weekday | smallint | — | 否 | — |
| band | character varying(8) | — | 否 | — |
| baseline_start | date | — | 否 | — |
| baseline_end | date | — | 否 | — |
| kind | character varying(16) | — | 否 | — |
| plan | character varying(500) | — | 否 | — |
| assigned_to_id | bigint | FK | 否 | `adc_user.id` |
| due_on | date | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| execution | character varying(500) | — | 否 | — |
| submitted_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| review_start | date | — | 是 | — |
| review_end | date | — | 是 | — |
| assessment | character varying(16) | — | 否 | — |
| review_note | character varying(500) | — | 否 | — |
| baseline | jsonb | — | 否 | — |
| comparison | jsonb | — | 否 | — |
| lock_version | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_appointment_impr_assigned_to_id_cac0d69e_fk_adc_user_`：`FOREIGN KEY (assigned_to_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_impr_reviewed_by_id_19d385a6_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_impr_submitted_by_id_1766aec5_fk_adc_user_`：`FOREIGN KEY (submitted_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_improvement_clinic_id_259f81d0_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_appointment_improvement_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_appointment_improvement_pkey`：`PRIMARY KEY (id)`。
- `adc_appointment_improvement_weekday_check`：`CHECK ((weekday >= 0))`。
- `improve_band`：`CHECK (((band)::text = ANY ((ARRAY['08_10'::character varying, '10_12'::character varying, '12_14'::character varying, '14_16'::character varying, '16_18'::character varying, '18_20'::character varying, 'OTHER'::character varying])::text[])))`。
- `improve_period`：`CHECK ((baseline_end >= baseline_start))`。
- `improve_review_independent`：`CHECK (((NOT ((state)::text = 'CLOSED'::text)) OR ((review_end IS NOT NULL) AND (review_start IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND (submitted_by_id IS NOT NULL) AND (NOT ((reviewed_by_id = submitted_by_id) AND (reviewed_by_id IS NOT NULL) AND (submitted_by_id IS NOT NULL))) AND (NOT ((reviewed_by_id = assigned_to_id) AND (reviewed_by_id IS NOT NULL))))))`。
- `improve_state`：`CHECK (((state)::text = ANY ((ARRAY['OPEN'::character varying, 'WORKING'::character varying, 'READY'::character varying, 'CLOSED'::character varying, 'CANCELLED'::character varying])::text[])))`。
- `improve_weekday`：`CHECK (((weekday >= 1) AND (weekday <= 7)))`。

索引（含条件唯一索引）：

- `adc_appointment_improvement_assigned_to_id_cac0d69e`：`CREATE INDEX adc_appointment_improvement_assigned_to_id_cac0d69e ON public.adc_appointment_improvement USING btree (assigned_to_id)`。
- `adc_appointment_improvement_clinic_id_259f81d0`：`CREATE INDEX adc_appointment_improvement_clinic_id_259f81d0 ON public.adc_appointment_improvement USING btree (clinic_id)`。
- `adc_appointment_improvement_pkey`：`CREATE UNIQUE INDEX adc_appointment_improvement_pkey ON public.adc_appointment_improvement USING btree (id)`。
- `adc_appointment_improvement_reviewed_by_id_19d385a6`：`CREATE INDEX adc_appointment_improvement_reviewed_by_id_19d385a6 ON public.adc_appointment_improvement USING btree (reviewed_by_id)`。
- `adc_appointment_improvement_submitted_by_id_1766aec5`：`CREATE INDEX adc_appointment_improvement_submitted_by_id_1766aec5 ON public.adc_appointment_improvement USING btree (submitted_by_id)`。
- `improve_clinic_state_due`：`CREATE INDEX improve_clinic_state_due ON public.adc_appointment_improvement USING btree (clinic_id, state, due_on)`。

跨表及历史触发器：


## adc_archive_amendment

模型：`clinical.ArchiveAmendment`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| archive_id | bigint | FK | 否 | `adc_clinical_archive.id` |
| base_package_id | bigint | FK | 否 | `adc_archive_package.id` |
| target | character varying(12) | — | 否 | — |
| candidate | jsonb | — | 否 | — |
| candidate_digest | character varying(64) | — | 否 | — |
| reason | character varying(1000) | — | 否 | — |
| requested_by_id | bigint | FK | 否 | `adc_user.id` |
| assigned_reviewer_id | bigint | FK | 否 | `adc_clinical_reviewer.id` |
| due_at | timestamp with time zone | — | 否 | — |
| requested_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| reviewer_id | bigint | FK | 是 | `adc_clinical_reviewer.id` |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_note | character varying(1000) | — | 否 | — |
| approval_scope | jsonb | — | 否 | — |
| result_document_id | bigint | UK / FK | 是 | `adc_clinical_document_version.id` |
| result_record_id | bigint | UK / FK | 是 | `adc_clinical_record_version.id` |

数据库约束：

- `adc_archive_amendmen_archive_id_06bdcb47_fk_adc_clini`：`FOREIGN KEY (archive_id) REFERENCES adc_clinical_archive(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendmen_assigned_reviewer_id_60c2412d_fk_adc_clini`：`FOREIGN KEY (assigned_reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendmen_base_package_id_64971c93_fk_adc_archi`：`FOREIGN KEY (base_package_id) REFERENCES adc_archive_package(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendmen_result_document_id_8d5ee00e_fk_adc_clini`：`FOREIGN KEY (result_document_id) REFERENCES adc_clinical_document_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendmen_result_record_id_181743bc_fk_adc_clini`：`FOREIGN KEY (result_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendmen_reviewer_id_b44de829_fk_adc_clini`：`FOREIGN KEY (reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendment_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_archive_amendment_pkey`：`PRIMARY KEY (id)`。
- `adc_archive_amendment_requested_by_id_ced73456_fk_adc_user_id`：`FOREIGN KEY (requested_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendment_result_document_id_key`：`UNIQUE (result_document_id)`。
- `adc_archive_amendment_result_record_id_key`：`UNIQUE (result_record_id)`。
- `adc_archive_amendment_reviewed_by_id_fec1fb99_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_amendment_revision_check`：`CHECK ((revision >= 0))`。
- `archive_amendment_result`：`CHECK ((((result_document_id IS NOT NULL) AND (result_record_id IS NULL) AND ((state)::text = 'APPLIED'::text) AND ((target)::text = 'DOCUMENT'::text)) OR ((result_document_id IS NULL) AND (result_record_id IS NOT NULL) AND ((state)::text = 'APPLIED'::text) AND ((target)::text = 'RECORD'::text)) OR ((NOT ((state)::text = 'APPLIED'::text)) AND (result_document_id IS NULL) AND (result_record_id IS NULL))))`。
- `archive_amendment_state`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'RETURNED'::character varying, 'REJECTED'::character varying, 'APPROVED'::character varying, 'APPLIED'::character varying, 'CANCELLED'::character varying])::text[])))`。
- `archive_amendment_target`：`CHECK (((target)::text = ANY ((ARRAY['DOCUMENT'::character varying, 'RECORD'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_archive_amendment_archive_id_06bdcb47`：`CREATE INDEX adc_archive_amendment_archive_id_06bdcb47 ON public.adc_archive_amendment USING btree (archive_id)`。
- `adc_archive_amendment_assigned_reviewer_id_60c2412d`：`CREATE INDEX adc_archive_amendment_assigned_reviewer_id_60c2412d ON public.adc_archive_amendment USING btree (assigned_reviewer_id)`。
- `adc_archive_amendment_base_package_id_64971c93`：`CREATE INDEX adc_archive_amendment_base_package_id_64971c93 ON public.adc_archive_amendment USING btree (base_package_id)`。
- `adc_archive_amendment_operation_id_key`：`CREATE UNIQUE INDEX adc_archive_amendment_operation_id_key ON public.adc_archive_amendment USING btree (operation_id)`。
- `adc_archive_amendment_pkey`：`CREATE UNIQUE INDEX adc_archive_amendment_pkey ON public.adc_archive_amendment USING btree (id)`。
- `adc_archive_amendment_requested_by_id_ced73456`：`CREATE INDEX adc_archive_amendment_requested_by_id_ced73456 ON public.adc_archive_amendment USING btree (requested_by_id)`。
- `adc_archive_amendment_result_document_id_key`：`CREATE UNIQUE INDEX adc_archive_amendment_result_document_id_key ON public.adc_archive_amendment USING btree (result_document_id)`。
- `adc_archive_amendment_result_record_id_key`：`CREATE UNIQUE INDEX adc_archive_amendment_result_record_id_key ON public.adc_archive_amendment USING btree (result_record_id)`。
- `adc_archive_amendment_reviewed_by_id_fec1fb99`：`CREATE INDEX adc_archive_amendment_reviewed_by_id_fec1fb99 ON public.adc_archive_amendment USING btree (reviewed_by_id)`。
- `adc_archive_amendment_reviewer_id_b44de829`：`CREATE INDEX adc_archive_amendment_reviewer_id_b44de829 ON public.adc_archive_amendment USING btree (reviewer_id)`。
- `archive_one_open_amendment`：`CREATE UNIQUE INDEX archive_one_open_amendment ON public.adc_archive_amendment USING btree (archive_id, target) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying])::text[]))`。

跨表及历史触发器：

- `archive_amendment_retained`：`CREATE TRIGGER archive_amendment_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_archive_amendment FOR EACH ROW EXECUTE FUNCTION adc_archive_amendment_guard()`。

## adc_archive_event

模型：`clinical.ArchiveEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| archive_id | bigint | FK | 否 | `adc_clinical_archive.id` |
| submission_id | bigint | FK | 是 | `adc_archive_submission.id` |
| amendment_id | bigint | FK | 是 | `adc_archive_amendment.id` |
| package_id | bigint | FK | 是 | `adc_archive_package.id` |
| actor_id | bigint | FK | 是 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| note | character varying(1000) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_archive_event_actor_id_ad986d56_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_event_amendment_id_b88b2607_fk_adc_archi`：`FOREIGN KEY (amendment_id) REFERENCES adc_archive_amendment(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_event_archive_id_3155a921_fk_adc_clini`：`FOREIGN KEY (archive_id) REFERENCES adc_clinical_archive(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_archive_event_package_id_f37377bc_fk_adc_archive_package_id`：`FOREIGN KEY (package_id) REFERENCES adc_archive_package(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_event_pkey`：`PRIMARY KEY (id)`。
- `adc_archive_event_submission_id_2363b688_fk_adc_archi`：`FOREIGN KEY (submission_id) REFERENCES adc_archive_submission(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_archive_event_actor_id_ad986d56`：`CREATE INDEX adc_archive_event_actor_id_ad986d56 ON public.adc_archive_event USING btree (actor_id)`。
- `adc_archive_event_amendment_id_b88b2607`：`CREATE INDEX adc_archive_event_amendment_id_b88b2607 ON public.adc_archive_event USING btree (amendment_id)`。
- `adc_archive_event_archive_id_3155a921`：`CREATE INDEX adc_archive_event_archive_id_3155a921 ON public.adc_archive_event USING btree (archive_id)`。
- `adc_archive_event_operation_id_key`：`CREATE UNIQUE INDEX adc_archive_event_operation_id_key ON public.adc_archive_event USING btree (operation_id)`。
- `adc_archive_event_package_id_f37377bc`：`CREATE INDEX adc_archive_event_package_id_f37377bc ON public.adc_archive_event USING btree (package_id)`。
- `adc_archive_event_pkey`：`CREATE UNIQUE INDEX adc_archive_event_pkey ON public.adc_archive_event USING btree (id)`。
- `adc_archive_event_submission_id_2363b688`：`CREATE INDEX adc_archive_event_submission_id_2363b688 ON public.adc_archive_event USING btree (submission_id)`。

跨表及历史触发器：

- `archive_event_retained`：`CREATE TRIGGER archive_event_retained BEFORE DELETE OR UPDATE ON public.adc_archive_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_archive_package

模型：`clinical.ArchivePackage`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| storage_key | character varying(255) | — | 否 | — |
| storage_sha256 | character varying(64) | — | 否 | — |
| storage_size | bigint | — | 是 | — |
| archive_id | bigint | FK | 否 | `adc_clinical_archive.id` |
| submission_id | bigint | UK / FK | 否 | `adc_archive_submission.id` |
| number | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_archive_package.id` |
| pdf | bytea | — | 否 | — |
| pdf_sha256 | character varying(64) | — | 否 | — |
| manifest | jsonb | — | 否 | — |
| renderer | character varying(64) | — | 否 | — |
| published_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_archive_package_archive_id_186909db_fk_adc_clini`：`FOREIGN KEY (archive_id) REFERENCES adc_clinical_archive(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_package_number_check`：`CHECK ((number >= 0))`。
- `adc_archive_package_pkey`：`PRIMARY KEY (id)`。
- `adc_archive_package_previous_id_47d16fe1_fk_adc_archi`：`FOREIGN KEY (previous_id) REFERENCES adc_archive_package(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_package_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_archive_package_storage_size_check`：`CHECK ((storage_size >= 0))`。
- `adc_archive_package_submission_id_0c5bae56_fk_adc_archi`：`FOREIGN KEY (submission_id) REFERENCES adc_archive_submission(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_package_submission_id_key`：`UNIQUE (submission_id)`。
- `archive_package_not_self`：`CHECK ((NOT ((previous_id = id) AND (previous_id IS NOT NULL))))`。
- `archive_package_number`：`UNIQUE (archive_id, number)`。
- `archive_package_previous`：`CHECK ((((number = 1) AND (previous_id IS NULL)) OR ((number > 1) AND (previous_id IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_archive_package_archive_id_186909db`：`CREATE INDEX adc_archive_package_archive_id_186909db ON public.adc_archive_package USING btree (archive_id)`。
- `adc_archive_package_pkey`：`CREATE UNIQUE INDEX adc_archive_package_pkey ON public.adc_archive_package USING btree (id)`。
- `adc_archive_package_previous_id_key`：`CREATE UNIQUE INDEX adc_archive_package_previous_id_key ON public.adc_archive_package USING btree (previous_id)`。
- `adc_archive_package_submission_id_key`：`CREATE UNIQUE INDEX adc_archive_package_submission_id_key ON public.adc_archive_package USING btree (submission_id)`。
- `archive_package_number`：`CREATE UNIQUE INDEX archive_package_number ON public.adc_archive_package USING btree (archive_id, number)`。

跨表及历史触发器：

- `archive_package_retained`：`CREATE TRIGGER archive_package_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_archive_package FOR EACH ROW EXECUTE FUNCTION adc_archive_package_guard()`。

## adc_archive_submission

模型：`clinical.ArchiveSubmission`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| archive_id | bigint | FK | 否 | `adc_clinical_archive.id` |
| number | integer | — | 否 | — |
| kind | character varying(12) | — | 否 | — |
| document_version_id | bigint | FK | 是 | `adc_clinical_document_version.id` |
| previous_package_id | bigint | FK | 是 | `adc_archive_package.id` |
| snapshot | jsonb | — | 否 | — |
| source_digest | character varying(64) | — | 否 | — |
| reason | character varying(1000) | — | 否 | — |
| submitted_by_id | bigint | FK | 否 | `adc_user.id` |
| assigned_reviewer_id | bigint | FK | 否 | `adc_clinical_reviewer.id` |
| due_at | timestamp with time zone | — | 否 | — |
| submitted_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| reviewer_id | bigint | FK | 是 | `adc_clinical_reviewer.id` |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_note | character varying(1000) | — | 否 | — |
| approval_scope | jsonb | — | 否 | — |
| attempts | integer | — | 否 | — |
| generation_error | character varying(40) | — | 否 | — |

数据库约束：

- `adc_archive_submissi_archive_id_dd8c0c1f_fk_adc_clini`：`FOREIGN KEY (archive_id) REFERENCES adc_clinical_archive(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_submissi_assigned_reviewer_id_f7eb7180_fk_adc_clini`：`FOREIGN KEY (assigned_reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_submissi_document_version_id_060355b8_fk_adc_clini`：`FOREIGN KEY (document_version_id) REFERENCES adc_clinical_document_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_submissi_previous_package_id_d5f4cfc8_fk_adc_archi`：`FOREIGN KEY (previous_package_id) REFERENCES adc_archive_package(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_submissi_reviewer_id_6c5580bc_fk_adc_clini`：`FOREIGN KEY (reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_submission_attempts_check`：`CHECK ((attempts >= 0))`。
- `adc_archive_submission_number_check`：`CHECK ((number >= 0))`。
- `adc_archive_submission_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_archive_submission_pkey`：`PRIMARY KEY (id)`。
- `adc_archive_submission_reviewed_by_id_8fab77dd_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_archive_submission_revision_check`：`CHECK ((revision >= 0))`。
- `adc_archive_submission_submitted_by_id_ad37b327_fk_adc_user_id`：`FOREIGN KEY (submitted_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `archive_requires_document`：`CHECK ((((kind)::text = 'MATERIALS'::text) OR (document_version_id IS NOT NULL)))`。
- `archive_submission_kind`：`CHECK (((kind)::text = ANY ((ARRAY['ARCHIVE'::character varying, 'MATERIALS'::character varying])::text[])))`。
- `archive_submission_number`：`UNIQUE (archive_id, number)`。
- `archive_submission_state`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'RETURNED'::character varying, 'REJECTED'::character varying, 'APPROVED'::character varying, 'FAILED'::character varying, 'STALE'::character varying, 'PUBLISHED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_archive_submission_archive_id_dd8c0c1f`：`CREATE INDEX adc_archive_submission_archive_id_dd8c0c1f ON public.adc_archive_submission USING btree (archive_id)`。
- `adc_archive_submission_assigned_reviewer_id_f7eb7180`：`CREATE INDEX adc_archive_submission_assigned_reviewer_id_f7eb7180 ON public.adc_archive_submission USING btree (assigned_reviewer_id)`。
- `adc_archive_submission_document_version_id_060355b8`：`CREATE INDEX adc_archive_submission_document_version_id_060355b8 ON public.adc_archive_submission USING btree (document_version_id)`。
- `adc_archive_submission_operation_id_key`：`CREATE UNIQUE INDEX adc_archive_submission_operation_id_key ON public.adc_archive_submission USING btree (operation_id)`。
- `adc_archive_submission_pkey`：`CREATE UNIQUE INDEX adc_archive_submission_pkey ON public.adc_archive_submission USING btree (id)`。
- `adc_archive_submission_previous_package_id_d5f4cfc8`：`CREATE INDEX adc_archive_submission_previous_package_id_d5f4cfc8 ON public.adc_archive_submission USING btree (previous_package_id)`。
- `adc_archive_submission_reviewed_by_id_8fab77dd`：`CREATE INDEX adc_archive_submission_reviewed_by_id_8fab77dd ON public.adc_archive_submission USING btree (reviewed_by_id)`。
- `adc_archive_submission_reviewer_id_6c5580bc`：`CREATE INDEX adc_archive_submission_reviewer_id_6c5580bc ON public.adc_archive_submission USING btree (reviewer_id)`。
- `adc_archive_submission_submitted_by_id_ad37b327`：`CREATE INDEX adc_archive_submission_submitted_by_id_ad37b327 ON public.adc_archive_submission USING btree (submitted_by_id)`。
- `archive_generation_queue`：`CREATE INDEX archive_generation_queue ON public.adc_archive_submission USING btree (state, submitted_at)`。
- `archive_one_open_submission`：`CREATE UNIQUE INDEX archive_one_open_submission ON public.adc_archive_submission USING btree (archive_id) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'FAILED'::character varying])::text[]))`。
- `archive_submission_number`：`CREATE UNIQUE INDEX archive_submission_number ON public.adc_archive_submission USING btree (archive_id, number)`。

跨表及历史触发器：

- `archive_submission_retained`：`CREATE TRIGGER archive_submission_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_archive_submission FOR EACH ROW EXECUTE FUNCTION adc_archive_submission_guard()`。

## adc_assistant_event

模型：`assistants.AssistantEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | uuid | UK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| audience | character varying(12) | — | 否 | — |
| intent | character varying(32) | — | 否 | — |
| mode | character varying(24) | — | 否 | — |
| result_code | character varying(40) | — | 否 | — |
| input_chars | integer | — | 否 | — |
| duration_ms | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_assistant_event_duration_ms_check`：`CHECK ((duration_ms >= 0))`。
- `adc_assistant_event_input_chars_check`：`CHECK ((input_chars >= 0))`。
- `adc_assistant_event_pkey`：`PRIMARY KEY (id)`。
- `adc_assistant_event_request_id_key`：`UNIQUE (request_id)`。
- `adc_assistant_event_user_id_32ab42ac_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_assistant_event_pkey`：`CREATE UNIQUE INDEX adc_assistant_event_pkey ON public.adc_assistant_event USING btree (id)`。
- `adc_assistant_event_request_id_key`：`CREATE UNIQUE INDEX adc_assistant_event_request_id_key ON public.adc_assistant_event USING btree (request_id)`。
- `adc_assistant_event_user_id_32ab42ac`：`CREATE INDEX adc_assistant_event_user_id_32ab42ac ON public.adc_assistant_event USING btree (user_id)`。

跨表及历史触发器：


## adc_audit_event

模型：`care.AuditEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| actor_id | bigint | FK | 是 | `adc_user.id` |
| visit_id | bigint | FK | 是 | `adc_visit.id` |
| correction_request_id | bigint | FK | 是 | `adc_correction_request.id` |
| event_type | character varying(48) | — | 否 | — |
| occurred_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| subject_type | character varying(32) | — | 否 | — |
| subject_key | character varying(80) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| change_summary | jsonb | — | 否 | — |

数据库约束：

- `adc_audit_event_actor_id_3e8fb4f4_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_audit_event_correction_request_i_7fafd744_fk_adc_corre`：`FOREIGN KEY (correction_request_id) REFERENCES adc_correction_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_audit_event_pkey`：`PRIMARY KEY (id)`。
- `adc_audit_event_visit_id_155d86a2_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_audit_event_actor_id_3e8fb4f4`：`CREATE INDEX adc_audit_event_actor_id_3e8fb4f4 ON public.adc_audit_event USING btree (actor_id)`。
- `adc_audit_event_correction_request_id_7fafd744`：`CREATE INDEX adc_audit_event_correction_request_id_7fafd744 ON public.adc_audit_event USING btree (correction_request_id)`。
- `adc_audit_event_pkey`：`CREATE UNIQUE INDEX adc_audit_event_pkey ON public.adc_audit_event USING btree (id)`。
- `adc_audit_event_visit_id_155d86a2`：`CREATE INDEX adc_audit_event_visit_id_155d86a2 ON public.adc_audit_event USING btree (visit_id)`。
- `audit_subject_time_idx`：`CREATE INDEX audit_subject_time_idx ON public.adc_audit_event USING btree (subject_type, subject_key, recorded_at)`。

跨表及历史触发器：

- `audit_history_guard`：`CREATE TRIGGER audit_history_guard BEFORE DELETE OR UPDATE ON public.adc_audit_event FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_availability_slot

模型：`scheduling.AvailabilitySlot`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| starts_at | timestamp with time zone | — | 否 | — |
| ends_at | timestamp with time zone | — | 否 | — |
| is_active | boolean | — | 否 | — |
| booking_paused | boolean | — | 否 | — |
| intake_revision | integer | — | 否 | — |

数据库约束：

- `adc_availability_slot_clinic_id_f510d79d_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_availability_slot_dentist_id_cd3e15fc_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_availability_slot_intake_revision_check`：`CHECK ((intake_revision >= 0))`。
- `adc_availability_slot_pkey`：`PRIMARY KEY (id)`。
- `slot_dentist_no_overlap`：`EXCLUDE USING gist (tstzrange(starts_at, ends_at, '[)'::text) WITH &&, dentist_id WITH =) WHERE (is_active)`。
- `slot_time_order`：`CHECK ((ends_at > starts_at))`。

索引（含条件唯一索引）：

- `adc_availability_slot_clinic_id_f510d79d`：`CREATE INDEX adc_availability_slot_clinic_id_f510d79d ON public.adc_availability_slot USING btree (clinic_id)`。
- `adc_availability_slot_dentist_id_cd3e15fc`：`CREATE INDEX adc_availability_slot_dentist_id_cd3e15fc ON public.adc_availability_slot USING btree (dentist_id)`。
- `adc_availability_slot_pkey`：`CREATE UNIQUE INDEX adc_availability_slot_pkey ON public.adc_availability_slot USING btree (id)`。
- `slot_clinic_start_idx`：`CREATE INDEX slot_clinic_start_idx ON public.adc_availability_slot USING btree (clinic_id, starts_at)`。
- `slot_dentist_no_overlap`：`CREATE INDEX slot_dentist_no_overlap ON public.adc_availability_slot USING gist (tstzrange(starts_at, ends_at, '[)'::text), dentist_id) WHERE is_active`。

跨表及历史触发器：

- `slot_history_guard`：`CREATE TRIGGER slot_history_guard BEFORE UPDATE ON public.adc_availability_slot FOR EACH ROW EXECUTE FUNCTION adc_protect_slot()`。

## adc_booking_service

模型：`scheduling.BookingService`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| department_id | bigint | FK | 否 | `adc_department.id` |
| code | character varying(40) | — | 否 | — |
| name | character varying(100) | — | 否 | — |
| duration_minutes | smallint | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_booking_service_department_id_b1cf9fa9_fk_adc_department_id`：`FOREIGN KEY (department_id) REFERENCES adc_department(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_booking_service_duration_minutes_check`：`CHECK ((duration_minutes >= 0))`。
- `adc_booking_service_pkey`：`PRIMARY KEY (id)`。
- `service_department_code`：`UNIQUE (department_id, code)`。
- `service_duration_valid`：`CHECK ((duration_minutes = ANY (ARRAY[15, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 180, 195, 210, 225, 240])))`。

索引（含条件唯一索引）：

- `adc_booking_service_department_id_b1cf9fa9`：`CREATE INDEX adc_booking_service_department_id_b1cf9fa9 ON public.adc_booking_service USING btree (department_id)`。
- `adc_booking_service_pkey`：`CREATE UNIQUE INDEX adc_booking_service_pkey ON public.adc_booking_service USING btree (id)`。
- `service_department_code`：`CREATE UNIQUE INDEX service_department_code ON public.adc_booking_service USING btree (department_id, code)`。

跨表及历史触发器：


## adc_booking_service_dentists

模型：`scheduling.BookingService_dentists`；ORM生成的连接表。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| bookingservice_id | bigint | FK | 否 | `adc_booking_service.id` |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |

数据库约束：

- `adc_booking_service__bookingservice_id_cd23e050_fk_adc_booki`：`FOREIGN KEY (bookingservice_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_booking_service__dentist_id_51362169_fk_adc_denti`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_booking_service_dent_bookingservice_id_dentis_13f7641e_uniq`：`UNIQUE (bookingservice_id, dentist_id)`。
- `adc_booking_service_dentists_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_booking_service_dent_bookingservice_id_dentis_13f7641e_uniq`：`CREATE UNIQUE INDEX adc_booking_service_dent_bookingservice_id_dentis_13f7641e_uniq ON public.adc_booking_service_dentists USING btree (bookingservice_id, dentist_id)`。
- `adc_booking_service_dentists_bookingservice_id_cd23e050`：`CREATE INDEX adc_booking_service_dentists_bookingservice_id_cd23e050 ON public.adc_booking_service_dentists USING btree (bookingservice_id)`。
- `adc_booking_service_dentists_dentist_id_51362169`：`CREATE INDEX adc_booking_service_dentists_dentist_id_51362169 ON public.adc_booking_service_dentists USING btree (dentist_id)`。
- `adc_booking_service_dentists_pkey`：`CREATE UNIQUE INDEX adc_booking_service_dentists_pkey ON public.adc_booking_service_dentists USING btree (id)`。

跨表及历史触发器：


## adc_cache_refresh_lease

模型：`adc_core.CacheRefreshLease`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| key | character varying(64) | PK | 否 | — |
| owner | uuid | — | 否 | — |
| expires | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_cache_refresh_lease_pkey`：`PRIMARY KEY (key)`。

索引（含条件唯一索引）：

- `adc_cache_refresh_lease_expires_idx`：`CREATE INDEX adc_cache_refresh_lease_expires_idx ON public.adc_cache_refresh_lease USING btree (expires)`。
- `adc_cache_refresh_lease_pkey`：`CREATE UNIQUE INDEX adc_cache_refresh_lease_pkey ON public.adc_cache_refresh_lease USING btree (key)`。

跨表及历史触发器：


## adc_cancellation_followup

模型：`operations.CancellationFollowUp`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | UK / FK | 否 | `adc_visit.id` |
| reason_code | character varying(16) | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| assigned_to_id | bigint | FK | 否 | `adc_user.id` |
| due_on | date | — | 是 | — |
| replacement_visit_id | bigint | FK | 是 | `adc_visit.id` |
| note | character varying(500) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_cancellation_fol_assigned_to_id_8b7042c1_fk_adc_user_`：`FOREIGN KEY (assigned_to_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cancellation_fol_replacement_visit_id_d62bf875_fk_adc_visit`：`FOREIGN KEY (replacement_visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cancellation_followup_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_cancellation_followup_pkey`：`PRIMARY KEY (id)`。
- `adc_cancellation_followup_visit_id_ae359afa_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cancellation_followup_visit_id_key`：`UNIQUE (visit_id)`。
- `cancel_follow_booking`：`CHECK (((NOT ((state)::text = 'REBOOKED'::text)) OR (replacement_visit_id IS NOT NULL)))`。
- `cancel_follow_pending_due`：`CHECK (((NOT ((state)::text = ANY ((ARRAY['OPEN'::character varying, 'WAITING'::character varying])::text[]))) OR (due_on IS NOT NULL)))`。
- `cancel_follow_reason`：`CHECK (((reason_code)::text = ANY ((ARRAY['UNSUPPLIED'::character varying, 'SCHEDULE'::character varying, 'CONTACT'::character varying, 'COST'::character varying, 'CLINIC'::character varying, 'OTHER'::character varying])::text[])))`。
- `cancel_follow_state`：`CHECK (((state)::text = ANY ((ARRAY['OPEN'::character varying, 'WAITING'::character varying, 'REBOOKED'::character varying, 'DECLINED'::character varying, 'NO_ACTION'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_cancellation_followup_assigned_to_id_8b7042c1`：`CREATE INDEX adc_cancellation_followup_assigned_to_id_8b7042c1 ON public.adc_cancellation_followup USING btree (assigned_to_id)`。
- `adc_cancellation_followup_pkey`：`CREATE UNIQUE INDEX adc_cancellation_followup_pkey ON public.adc_cancellation_followup USING btree (id)`。
- `adc_cancellation_followup_replacement_visit_id_d62bf875`：`CREATE INDEX adc_cancellation_followup_replacement_visit_id_d62bf875 ON public.adc_cancellation_followup USING btree (replacement_visit_id)`。
- `adc_cancellation_followup_visit_id_key`：`CREATE UNIQUE INDEX adc_cancellation_followup_visit_id_key ON public.adc_cancellation_followup USING btree (visit_id)`。

跨表及历史触发器：


## adc_cash_entry

模型：`finance.CashEntry`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| operation_id | uuid | UK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| invoice_id | bigint | FK | 是 | `adc_invoice.id` |
| advance_patient_id | bigint | FK | 是 | `adc_patient.id` |
| based_record_version_id | bigint | FK | 是 | `adc_visit_record_version.id` |
| equipment_event_id | bigint | FK | 是 | `adc_equipment_event.id` |
| equipment_cost_amendment_id | bigint | FK | 是 | `adc_equipment_cost_amendment.id` |
| reversal_of_id | bigint | FK | 是 | `adc_cash_entry.id` |
| kind | character varying(24) | — | 否 | — |
| amount | numeric(16,2) | — | 否 | — |
| occurred_on | date | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| review_operation_id | character varying(64) | — | 是 | — |

数据库约束：

- `adc_cash_entry_advance_patient_id_8e11f773_fk_adc_patient_id`：`FOREIGN KEY (advance_patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_based_record_version_22b48b6f_fk_adc_visit`：`FOREIGN KEY (based_record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_clinic_id_6376e513_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_equipment_cost_amend_57ace712_fk_adc_equip`：`FOREIGN KEY (equipment_cost_amendment_id) REFERENCES adc_equipment_cost_amendment(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_equipment_event_id_4633ba3f_fk_adc_equip`：`FOREIGN KEY (equipment_event_id) REFERENCES adc_equipment_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_invoice_id_71163834_fk_adc_invoice_id`：`FOREIGN KEY (invoice_id) REFERENCES adc_invoice(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_cash_entry_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_cash_entry_pkey`：`PRIMARY KEY (id)`。
- `adc_cash_entry_prepared_by_id_9c735baa_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_reversal_of_id_dd479024_fk_adc_cash_entry_id`：`FOREIGN KEY (reversal_of_id) REFERENCES adc_cash_entry(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_entry_reviewed_by_id_f7f3a418_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `cash_amount_positive`：`CHECK ((amount > (0)::numeric))`。
- `cash_cost_requires_equipment`：`CHECK (((equipment_cost_amendment_id IS NULL) OR (equipment_event_id IS NOT NULL)))`。
- `cash_exact_source`：`CHECK ((((advance_patient_id IS NULL) AND (based_record_version_id IS NOT NULL) AND (equipment_event_id IS NULL) AND (invoice_id IS NOT NULL) AND ((kind)::text = ANY ((ARRAY['RECEIPT'::character varying, 'REFUND'::character varying])::text[]))) OR ((advance_patient_id IS NULL) AND (based_record_version_id IS NULL) AND (equipment_event_id IS NOT NULL) AND (invoice_id IS NULL) AND ((kind)::text = ANY ((ARRAY['EQUIPMENT_EXPENSE'::character varying, 'EXPENSE_REVERSAL'::character varying])::text[]))) OR ((advance_patient_id IS NOT NULL) AND (based_record_version_id IS NULL) AND (equipment_event_id IS NULL) AND (invoice_id IS NULL) AND ((((kind)::text = 'RECEIPT'::text) AND (reversal_of_id IS NULL)) OR (((kind)::text = 'REFUND'::text) AND (reversal_of_id IS NOT NULL))))))`。
- `cash_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['RECEIPT'::character varying, 'REFUND'::character varying, 'EQUIPMENT_EXPENSE'::character varying, 'EXPENSE_REVERSAL'::character varying])::text[])))`。
- `cash_no_self_review`：`CHECK ((NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL))))`。
- `cash_review_metadata`：`CHECK ((((lock_version = 0) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((lock_version = 1) AND (reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['POSTED'::character varying, 'REJECTED'::character varying])::text[])))))`。
- `cash_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'POSTED'::character varying, 'REJECTED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_cash_entry_advance_patient_id_8e11f773`：`CREATE INDEX adc_cash_entry_advance_patient_id_8e11f773 ON public.adc_cash_entry USING btree (advance_patient_id)`。
- `adc_cash_entry_based_record_version_id_22b48b6f`：`CREATE INDEX adc_cash_entry_based_record_version_id_22b48b6f ON public.adc_cash_entry USING btree (based_record_version_id)`。
- `adc_cash_entry_clinic_id_6376e513`：`CREATE INDEX adc_cash_entry_clinic_id_6376e513 ON public.adc_cash_entry USING btree (clinic_id)`。
- `adc_cash_entry_equipment_cost_amendment_id_57ace712`：`CREATE INDEX adc_cash_entry_equipment_cost_amendment_id_57ace712 ON public.adc_cash_entry USING btree (equipment_cost_amendment_id)`。
- `adc_cash_entry_equipment_event_id_4633ba3f`：`CREATE INDEX adc_cash_entry_equipment_event_id_4633ba3f ON public.adc_cash_entry USING btree (equipment_event_id)`。
- `adc_cash_entry_invoice_id_71163834`：`CREATE INDEX adc_cash_entry_invoice_id_71163834 ON public.adc_cash_entry USING btree (invoice_id)`。
- `adc_cash_entry_operation_id_key`：`CREATE UNIQUE INDEX adc_cash_entry_operation_id_key ON public.adc_cash_entry USING btree (operation_id)`。
- `adc_cash_entry_pkey`：`CREATE UNIQUE INDEX adc_cash_entry_pkey ON public.adc_cash_entry USING btree (id)`。
- `adc_cash_entry_prepared_by_id_9c735baa`：`CREATE INDEX adc_cash_entry_prepared_by_id_9c735baa ON public.adc_cash_entry USING btree (prepared_by_id)`。
- `adc_cash_entry_reversal_of_id_dd479024`：`CREATE INDEX adc_cash_entry_reversal_of_id_dd479024 ON public.adc_cash_entry USING btree (reversal_of_id)`。
- `adc_cash_entry_reviewed_by_id_f7f3a418`：`CREATE INDEX adc_cash_entry_reviewed_by_id_f7f3a418 ON public.adc_cash_entry USING btree (reviewed_by_id)`。
- `cash_advance_clinic_state_idx`：`CREATE INDEX cash_advance_clinic_state_idx ON public.adc_cash_entry USING btree (clinic_id, advance_patient_id, state) WHERE (advance_patient_id IS NOT NULL)`。
- `cash_clinic_day_idx`：`CREATE INDEX cash_clinic_day_idx ON public.adc_cash_entry USING btree (clinic_id, occurred_on)`。
- `cash_clinic_state_date_idx`：`CREATE INDEX cash_clinic_state_date_idx ON public.adc_cash_entry USING btree (clinic_id, state, occurred_on)`。
- `cash_one_live_reversal`：`CREATE UNIQUE INDEX cash_one_live_reversal ON public.adc_cash_entry USING btree (reversal_of_id) WHERE ((advance_patient_id IS NULL) AND (reversal_of_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'POSTED'::character varying])::text[])))`。
- `cash_review_operation_unique`：`CREATE UNIQUE INDEX cash_review_operation_unique ON public.adc_cash_entry USING btree (review_operation_id) WHERE ((review_operation_id IS NOT NULL) AND (NOT ((review_operation_id)::text = ''::text)))`。

跨表及历史触发器：

- `aaa_daily_cash_lock`：`CREATE TRIGGER aaa_daily_cash_lock BEFORE INSERT OR UPDATE ON public.adc_cash_entry FOR EACH ROW EXECUTE FUNCTION adc_daily_cash_lock()`。
- `advance_refund_history`：`CREATE TRIGGER advance_refund_history BEFORE INSERT OR UPDATE ON public.adc_cash_entry FOR EACH ROW EXECUTE FUNCTION adc_advance_refund_history()`。
- `cash_entry_history`：`CREATE TRIGGER cash_entry_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_cash_entry FOR EACH ROW EXECUTE FUNCTION adc_cash_history_guard()`。

## adc_cash_evidence

模型：`finance.CashEvidenceVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| cash_entry_id | bigint | FK | 否 | `adc_cash_entry.id` |
| account_id | bigint | FK | 否 | `adc_payment_account.id` |
| reference | character varying(80) | — | 否 | — |
| version | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_cash_evidence.id` |
| initial | boolean | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_cash_evidence_account_id_4e3f5a14_fk_adc_payment_account_id`：`FOREIGN KEY (account_id) REFERENCES adc_payment_account(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_evidence_cash_entry_id_55e92d71_fk_adc_cash_entry_id`：`FOREIGN KEY (cash_entry_id) REFERENCES adc_cash_entry(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_evidence_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_cash_evidence_pkey`：`PRIMARY KEY (id)`。
- `adc_cash_evidence_prepared_by_id_cbe61383_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_evidence_previous_id_250d31ac_fk_adc_cash_evidence_id`：`FOREIGN KEY (previous_id) REFERENCES adc_cash_evidence(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_evidence_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_cash_evidence_reviewed_by_id_3250b8bc_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cash_evidence_version_check`：`CHECK ((version >= 0))`。
- `cash_evidence_positive_version`：`CHECK ((version >= 1))`。
- `cash_evidence_review_metadata`：`CHECK (((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['APPROVED'::character varying, 'REJECTED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。
- `cash_evidence_separate_review`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `cash_evidence_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying])::text[])))`。
- `cash_evidence_version_unique`：`UNIQUE (cash_entry_id, version)`。
- `evidence_matches_current`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_cash_evidence_account_id_4e3f5a14`：`CREATE INDEX adc_cash_evidence_account_id_4e3f5a14 ON public.adc_cash_evidence USING btree (account_id)`。
- `adc_cash_evidence_cash_entry_id_55e92d71`：`CREATE INDEX adc_cash_evidence_cash_entry_id_55e92d71 ON public.adc_cash_evidence USING btree (cash_entry_id)`。
- `adc_cash_evidence_operation_id_key`：`CREATE UNIQUE INDEX adc_cash_evidence_operation_id_key ON public.adc_cash_evidence USING btree (operation_id)`。
- `adc_cash_evidence_pkey`：`CREATE UNIQUE INDEX adc_cash_evidence_pkey ON public.adc_cash_evidence USING btree (id)`。
- `adc_cash_evidence_prepared_by_id_cbe61383`：`CREATE INDEX adc_cash_evidence_prepared_by_id_cbe61383 ON public.adc_cash_evidence USING btree (prepared_by_id)`。
- `adc_cash_evidence_previous_id_key`：`CREATE UNIQUE INDEX adc_cash_evidence_previous_id_key ON public.adc_cash_evidence USING btree (previous_id)`。
- `adc_cash_evidence_reviewed_by_id_3250b8bc`：`CREATE INDEX adc_cash_evidence_reviewed_by_id_3250b8bc ON public.adc_cash_evidence USING btree (reviewed_by_id)`。
- `cash_evidence_account_ref_idx`：`CREATE INDEX cash_evidence_account_ref_idx ON public.adc_cash_evidence USING btree (account_id, reference)`。
- `cash_evidence_one_pending`：`CREATE UNIQUE INDEX cash_evidence_one_pending ON public.adc_cash_evidence USING btree (cash_entry_id) WHERE ((state)::text = 'PENDING'::text)`。
- `cash_evidence_version_unique`：`CREATE UNIQUE INDEX cash_evidence_version_unique ON public.adc_cash_evidence USING btree (cash_entry_id, version)`。

跨表及历史触发器：

- `advance_refund_evidence`：`CREATE TRIGGER advance_refund_evidence BEFORE INSERT ON public.adc_cash_evidence FOR EACH ROW EXECUTE FUNCTION adc_advance_refund_evidence()`。
- `cash_evidence_history`：`CREATE TRIGGER cash_evidence_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_cash_evidence FOR EACH ROW EXECUTE FUNCTION adc_financial_evidence_guard()`。
- `evidence_matches_current`：`CREATE CONSTRAINT TRIGGER evidence_matches_current AFTER INSERT OR UPDATE ON public.adc_cash_evidence DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_evidence_commit_guard()`。

## adc_clinic

模型：`registry.Clinic`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_code | character varying(24) | UK | 否 | — |
| name | character varying(120) | — | 否 | — |
| postal_address | character varying(255) | — | 否 | — |
| supervisor_name | character varying(80) | — | 否 | — |
| phone | character varying(32) | — | 否 | — |
| email | character varying(254) | — | 否 | — |
| area_sqm | numeric(10,2) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_clinic_clinic_code_key`：`UNIQUE (clinic_code)`。
- `adc_clinic_pkey`：`PRIMARY KEY (id)`。
- `clinic_area_positive`：`CHECK ((area_sqm > (0)::numeric))`。

索引（含条件唯一索引）：

- `adc_clinic_clinic_code_0f024ec6_like`：`CREATE INDEX adc_clinic_clinic_code_0f024ec6_like ON public.adc_clinic USING btree (clinic_code varchar_pattern_ops)`。
- `adc_clinic_clinic_code_key`：`CREATE UNIQUE INDEX adc_clinic_clinic_code_key ON public.adc_clinic USING btree (clinic_code)`。
- `adc_clinic_pkey`：`CREATE UNIQUE INDEX adc_clinic_pkey ON public.adc_clinic USING btree (id)`。

跨表及历史触发器：


## adc_clinic_directory

模型：`registry.ClinicDirectory`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | UK / FK | 否 | `adc_clinic.id` |
| display_name | character varying(120) | — | 否 | — |
| province | character varying(40) | — | 否 | — |
| city | character varying(40) | — | 否 | — |
| district | character varying(60) | — | 否 | — |
| address | character varying(255) | — | 否 | — |
| entrance | character varying(160) | — | 否 | — |
| public_phone | character varying(32) | — | 否 | — |
| latitude | numeric(9,6) | — | 是 | — |
| longitude | numeric(10,6) | — | 是 | — |
| map_latitude | numeric(9,6) | — | 是 | — |
| map_longitude | numeric(10,6) | — | 是 | — |
| coordinate_source | character varying(160) | — | 否 | — |
| synthetic | boolean | — | 否 | — |
| is_published | boolean | — | 否 | — |
| revision | integer | — | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinic_directory_clinic_id_a0fe496b_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_directory_clinic_id_key`：`UNIQUE (clinic_id)`。
- `adc_clinic_directory_pkey`：`PRIMARY KEY (id)`。
- `adc_clinic_directory_revision_check`：`CHECK ((revision >= 0))`。
- `directory_gcj02_pair`：`CHECK ((((map_latitude IS NULL) AND (map_longitude IS NULL)) OR ((map_latitude >= ('-90'::integer)::numeric) AND (map_latitude IS NOT NULL) AND (map_latitude <= (90)::numeric) AND (map_longitude >= ('-180'::integer)::numeric) AND (map_longitude IS NOT NULL) AND (map_longitude <= (180)::numeric))))`。
- `directory_wgs84_pair`：`CHECK ((((latitude IS NULL) AND (longitude IS NULL)) OR ((latitude >= ('-90'::integer)::numeric) AND (latitude IS NOT NULL) AND (latitude <= (90)::numeric) AND (longitude >= ('-180'::integer)::numeric) AND (longitude IS NOT NULL) AND (longitude <= (180)::numeric))))`。

索引（含条件唯一索引）：

- `adc_clinic_directory_clinic_id_key`：`CREATE UNIQUE INDEX adc_clinic_directory_clinic_id_key ON public.adc_clinic_directory USING btree (clinic_id)`。
- `adc_clinic_directory_pkey`：`CREATE UNIQUE INDEX adc_clinic_directory_pkey ON public.adc_clinic_directory USING btree (id)`。

跨表及历史触发器：


## adc_clinic_directory_revision

模型：`registry.ClinicDirectoryRevision`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| directory_id | bigint | FK | 否 | `adc_clinic_directory.id` |
| revision | integer | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinic_directory_directory_id_1f7f6192_fk_adc_clini`：`FOREIGN KEY (directory_id) REFERENCES adc_clinic_directory(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_directory_revision_actor_id_8340c772_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_directory_revision_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinic_directory_revision_pkey`：`PRIMARY KEY (id)`。
- `adc_clinic_directory_revision_revision_check`：`CHECK ((revision >= 0))`。
- `directory_revision_unique`：`UNIQUE (directory_id, revision)`。

索引（含条件唯一索引）：

- `adc_clinic_directory_revision_actor_id_8340c772`：`CREATE INDEX adc_clinic_directory_revision_actor_id_8340c772 ON public.adc_clinic_directory_revision USING btree (actor_id)`。
- `adc_clinic_directory_revision_directory_id_1f7f6192`：`CREATE INDEX adc_clinic_directory_revision_directory_id_1f7f6192 ON public.adc_clinic_directory_revision USING btree (directory_id)`。
- `adc_clinic_directory_revision_operation_id_key`：`CREATE UNIQUE INDEX adc_clinic_directory_revision_operation_id_key ON public.adc_clinic_directory_revision USING btree (operation_id)`。
- `adc_clinic_directory_revision_pkey`：`CREATE UNIQUE INDEX adc_clinic_directory_revision_pkey ON public.adc_clinic_directory_revision USING btree (id)`。
- `directory_revision_unique`：`CREATE UNIQUE INDEX directory_revision_unique ON public.adc_clinic_directory_revision USING btree (directory_id, revision)`。

跨表及历史触发器：

- `directory_revision_history`：`CREATE TRIGGER directory_revision_history BEFORE DELETE OR UPDATE ON public.adc_clinic_directory_revision FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_clinic_module_activation

模型：`registry.ClinicModuleActivation`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| module_code | character varying(24) | — | 否 | — |
| operating_mode | character varying(12) | — | 否 | — |
| operating_revision | integer | — | 否 | — |
| requested_by_id | bigint | FK | 否 | `adc_user.id` |
| reviewed_by_id | bigint | FK | 否 | `adc_user.id` |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinic_module_ac_clinic_id_4799fadf_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_module_ac_requested_by_id_930742c3_fk_adc_user_`：`FOREIGN KEY (requested_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_module_ac_reviewed_by_id_84df25ce_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_module_activation_operating_revision_check`：`CHECK ((operating_revision >= 0))`。
- `adc_clinic_module_activation_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinic_module_activation_pkey`：`PRIMARY KEY (id)`。
- `clinic_module_activation_key`：`UNIQUE (clinic_id, module_code)`。
- `clinic_module_activation_two_people`：`CHECK ((NOT (requested_by_id = reviewed_by_id)))`。
- `clinic_module_activation_values`：`CHECK ((((module_code)::text = ANY ((ARRAY['PRESCRIPTION'::character varying, 'DISPENSING'::character varying, 'SUPPLIES_NURSING'::character varying, 'INSURANCE_ESTIMATION'::character varying])::text[])) AND ((operating_mode)::text = ANY ((ARRAY['DISABLED'::character varying, 'REHEARSAL'::character varying, 'PRODUCTION'::character varying])::text[])) AND (operating_revision >= 1)))`。

索引（含条件唯一索引）：

- `adc_clinic_module_activation_operation_id_key`：`CREATE UNIQUE INDEX adc_clinic_module_activation_operation_id_key ON public.adc_clinic_module_activation USING btree (operation_id)`。
- `adc_clinic_module_activation_pkey`：`CREATE UNIQUE INDEX adc_clinic_module_activation_pkey ON public.adc_clinic_module_activation USING btree (id)`。
- `clinic_module_activation_key`：`CREATE UNIQUE INDEX clinic_module_activation_key ON public.adc_clinic_module_activation USING btree (clinic_id, module_code)`。

跨表及历史触发器：

- `clinic_module_revision_history`：`CREATE TRIGGER clinic_module_revision_history BEFORE DELETE OR UPDATE ON public.adc_clinic_module_activation FOR EACH ROW EXECUTE FUNCTION adc_guard_clinic_module_revision()`。

## adc_clinic_module_activation_request

模型：`registry.ClinicModuleActivationRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| module_code | character varying(24) | — | 否 | — |
| operating_mode | character varying(12) | — | 否 | — |
| based_on_revision | integer | — | 否 | — |
| state | character varying(10) | — | 否 | — |
| requested_by_id | bigint | FK | 否 | `adc_user.id` |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| review_operation_id | uuid | UK | 是 | — |
| created_at | timestamp with time zone | — | 否 | — |
| reviewed_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_clinic_module_ac_clinic_id_0e38b391_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_module_ac_requested_by_id_8478609e_fk_adc_user_`：`FOREIGN KEY (requested_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_module_ac_reviewed_by_id_72c77ede_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_module_activation_request_based_on_revision_check`：`CHECK ((based_on_revision >= 0))`。
- `adc_clinic_module_activation_request_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinic_module_activation_request_pkey`：`PRIMARY KEY (id)`。
- `adc_clinic_module_activation_request_review_operation_id_key`：`UNIQUE (review_operation_id)`。
- `clinic_module_request_review_state`：`CHECK ((((review_operation_id IS NULL) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((review_operation_id IS NOT NULL) AND (reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['APPROVED'::character varying, 'REJECTED'::character varying])::text[])))))`。
- `clinic_module_request_two_people`：`CHECK (((reviewed_by_id IS NULL) OR (NOT (requested_by_id = reviewed_by_id))))`。
- `clinic_module_request_values`：`CHECK ((((module_code)::text = ANY ((ARRAY['PRESCRIPTION'::character varying, 'DISPENSING'::character varying, 'SUPPLIES_NURSING'::character varying, 'INSURANCE_ESTIMATION'::character varying])::text[])) AND ((operating_mode)::text = ANY ((ARRAY['DISABLED'::character varying, 'REHEARSAL'::character varying, 'PRODUCTION'::character varying])::text[]))))`。

索引（含条件唯一索引）：

- `adc_clinic_module_activation_request_operation_id_key`：`CREATE UNIQUE INDEX adc_clinic_module_activation_request_operation_id_key ON public.adc_clinic_module_activation_request USING btree (operation_id)`。
- `adc_clinic_module_activation_request_pkey`：`CREATE UNIQUE INDEX adc_clinic_module_activation_request_pkey ON public.adc_clinic_module_activation_request USING btree (id)`。
- `adc_clinic_module_activation_request_review_operation_id_key`：`CREATE UNIQUE INDEX adc_clinic_module_activation_request_review_operation_id_key ON public.adc_clinic_module_activation_request USING btree (review_operation_id)`。
- `clinic_module_request_one_pending`：`CREATE UNIQUE INDEX clinic_module_request_one_pending ON public.adc_clinic_module_activation_request USING btree (clinic_id, module_code) WHERE ((state)::text = 'PENDING'::text)`。

跨表及历史触发器：

- `clinic_module_request_history`：`CREATE TRIGGER clinic_module_request_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_clinic_module_activation_request FOR EACH ROW EXECUTE FUNCTION adc_guard_clinic_module_request()`。

## adc_clinic_profile_policy

模型：`registry.ClinicProfilePolicy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | UK / FK | 否 | `adc_clinic.id` |
| roster_enforced | boolean | — | 否 | — |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_clinic_profile_policy_clinic_id_6e3d8dc0_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinic_profile_policy_clinic_id_key`：`UNIQUE (clinic_id)`。
- `adc_clinic_profile_policy_pkey`：`PRIMARY KEY (id)`。
- `adc_clinic_profile_policy_revision_check`：`CHECK ((revision >= 0))`。

索引（含条件唯一索引）：

- `adc_clinic_profile_policy_clinic_id_key`：`CREATE UNIQUE INDEX adc_clinic_profile_policy_clinic_id_key ON public.adc_clinic_profile_policy USING btree (clinic_id)`。
- `adc_clinic_profile_policy_pkey`：`CREATE UNIQUE INDEX adc_clinic_profile_policy_pkey ON public.adc_clinic_profile_policy USING btree (id)`。

跨表及历史触发器：


## adc_clinical_archive

模型：`clinical.ClinicalArchive`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| encounter_id | bigint | UK / FK | 否 | `adc_clinical_encounter.id` |
| responsible_id | bigint | FK | 否 | `adc_user.id` |
| due_at | timestamp with time zone | — | 否 | — |
| supplement_due_at | timestamp with time zone | — | 是 | — |
| revision | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_archive_encounter_id_d19a90d6_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_archive_encounter_id_key`：`UNIQUE (encounter_id)`。
- `adc_clinical_archive_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_archive_responsible_id_4f5a0b90_fk_adc_user_id`：`FOREIGN KEY (responsible_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_archive_revision_check`：`CHECK ((revision >= 0))`。

索引（含条件唯一索引）：

- `adc_clinical_archive_encounter_id_key`：`CREATE UNIQUE INDEX adc_clinical_archive_encounter_id_key ON public.adc_clinical_archive USING btree (encounter_id)`。
- `adc_clinical_archive_pkey`：`CREATE UNIQUE INDEX adc_clinical_archive_pkey ON public.adc_clinical_archive USING btree (id)`。
- `adc_clinical_archive_responsible_id_4f5a0b90`：`CREATE INDEX adc_clinical_archive_responsible_id_4f5a0b90 ON public.adc_clinical_archive USING btree (responsible_id)`。

跨表及历史触发器：

- `archive_head_retained`：`CREATE TRIGGER archive_head_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_archive FOR EACH ROW EXECUTE FUNCTION adc_archive_head_guard()`。

## adc_clinical_authority_event

模型：`clinical.ClinicalAuthorityEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| authorization_id | bigint | FK | 是 | `adc_professional_authorization.id` |
| reviewer_id | bigint | FK | 是 | `adc_clinical_reviewer.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| prior_state | character varying(16) | — | 否 | — |
| resulting_state | character varying(16) | — | 否 | — |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_authori_authorization_id_e567421b_fk_adc_profe`：`FOREIGN KEY (authorization_id) REFERENCES adc_professional_authorization(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_authori_clinic_id_5e18f617_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_authori_reviewer_id_bad7ae76_fk_adc_clini`：`FOREIGN KEY (reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_authority_event_actor_id_132e9bac_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_authority_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinical_authority_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_clinical_authority_event_actor_id_132e9bac`：`CREATE INDEX adc_clinical_authority_event_actor_id_132e9bac ON public.adc_clinical_authority_event USING btree (actor_id)`。
- `adc_clinical_authority_event_authorization_id_e567421b`：`CREATE INDEX adc_clinical_authority_event_authorization_id_e567421b ON public.adc_clinical_authority_event USING btree (authorization_id)`。
- `adc_clinical_authority_event_clinic_id_5e18f617`：`CREATE INDEX adc_clinical_authority_event_clinic_id_5e18f617 ON public.adc_clinical_authority_event USING btree (clinic_id)`。
- `adc_clinical_authority_event_operation_id_key`：`CREATE UNIQUE INDEX adc_clinical_authority_event_operation_id_key ON public.adc_clinical_authority_event USING btree (operation_id)`。
- `adc_clinical_authority_event_pkey`：`CREATE UNIQUE INDEX adc_clinical_authority_event_pkey ON public.adc_clinical_authority_event USING btree (id)`。
- `adc_clinical_authority_event_reviewer_id_bad7ae76`：`CREATE INDEX adc_clinical_authority_event_reviewer_id_bad7ae76 ON public.adc_clinical_authority_event USING btree (reviewer_id)`。

跨表及历史触发器：

- `clinical_authority_history`：`CREATE TRIGGER clinical_authority_history BEFORE DELETE OR UPDATE ON public.adc_clinical_authority_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_authority_policy

模型：`clinical.ClinicalAuthorityPolicy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | UK / FK | 否 | `adc_clinic.id` |
| activated_by_id | bigint | FK | 否 | `adc_user.id` |
| activated_at | timestamp with time zone | — | 否 | — |
| reference | character varying(160) | — | 否 | — |

数据库约束：

- `adc_clinical_authori_activated_by_id_d67b0d00_fk_adc_user_`：`FOREIGN KEY (activated_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_authori_clinic_id_a3b780ca_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_authority_policy_clinic_id_key`：`UNIQUE (clinic_id)`。
- `adc_clinical_authority_policy_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_clinical_authority_policy_activated_by_id_d67b0d00`：`CREATE INDEX adc_clinical_authority_policy_activated_by_id_d67b0d00 ON public.adc_clinical_authority_policy USING btree (activated_by_id)`。
- `adc_clinical_authority_policy_clinic_id_key`：`CREATE UNIQUE INDEX adc_clinical_authority_policy_clinic_id_key ON public.adc_clinical_authority_policy USING btree (clinic_id)`。
- `adc_clinical_authority_policy_pkey`：`CREATE UNIQUE INDEX adc_clinical_authority_policy_pkey ON public.adc_clinical_authority_policy USING btree (id)`。

跨表及历史触发器：

- `clinical_activation_history`：`CREATE TRIGGER clinical_activation_history BEFORE DELETE OR UPDATE ON public.adc_clinical_authority_policy FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_consent_rule

模型：`clinical.ClinicalConsentRule`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| operation_id | uuid | UK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| treatment_type_id | bigint | FK | 否 | `adc_treatment_type.id` |
| number | integer | — | 否 | — |
| mode | character varying(16) | — | 否 | — |
| reference | character varying(500) | — | 否 | — |
| explanation | character varying(1000) | — | 否 | — |
| published_by_id | bigint | FK | 否 | `adc_user.id` |
| reviewer_id | bigint | FK | 否 | `adc_clinical_reviewer.id` |
| published_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_consent_published_by_id_1dde92de_fk_adc_user_`：`FOREIGN KEY (published_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_consent_reviewer_id_e6ef7dbf_fk_adc_clini`：`FOREIGN KEY (reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_consent_rule_clinic_id_2485af30_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_consent_rule_number_check`：`CHECK ((number >= 0))`。
- `adc_clinical_consent_rule_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinical_consent_rule_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_consent_treatment_type_id_8c76717a_fk_adc_treat`：`FOREIGN KEY (treatment_type_id) REFERENCES adc_treatment_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `clinical_rule_mode`：`CHECK (((mode)::text = ANY ((ARRAY['CONSENT'::character varying, 'COMMUNICATION'::character varying, 'REVIEW'::character varying])::text[])))`。
- `clinical_rule_number`：`UNIQUE (clinic_id, treatment_type_id, number)`。

索引（含条件唯一索引）：

- `adc_clinical_consent_rule_clinic_id_2485af30`：`CREATE INDEX adc_clinical_consent_rule_clinic_id_2485af30 ON public.adc_clinical_consent_rule USING btree (clinic_id)`。
- `adc_clinical_consent_rule_operation_id_key`：`CREATE UNIQUE INDEX adc_clinical_consent_rule_operation_id_key ON public.adc_clinical_consent_rule USING btree (operation_id)`。
- `adc_clinical_consent_rule_pkey`：`CREATE UNIQUE INDEX adc_clinical_consent_rule_pkey ON public.adc_clinical_consent_rule USING btree (id)`。
- `adc_clinical_consent_rule_published_by_id_1dde92de`：`CREATE INDEX adc_clinical_consent_rule_published_by_id_1dde92de ON public.adc_clinical_consent_rule USING btree (published_by_id)`。
- `adc_clinical_consent_rule_reviewer_id_e6ef7dbf`：`CREATE INDEX adc_clinical_consent_rule_reviewer_id_e6ef7dbf ON public.adc_clinical_consent_rule USING btree (reviewer_id)`。
- `adc_clinical_consent_rule_treatment_type_id_8c76717a`：`CREATE INDEX adc_clinical_consent_rule_treatment_type_id_8c76717a ON public.adc_clinical_consent_rule USING btree (treatment_type_id)`。
- `clinical_rule_number`：`CREATE UNIQUE INDEX clinical_rule_number ON public.adc_clinical_consent_rule USING btree (clinic_id, treatment_type_id, number)`。

跨表及历史触发器：

- `clinical_rule_retained`：`CREATE TRIGGER clinical_rule_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_consent_rule FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_document

模型：`clinical.ClinicalDocument`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| encounter_id | bigint | UK / FK | 否 | `adc_clinical_encounter.id` |
| responsible_id | bigint | FK | 否 | `adc_user.id` |
| due_at | timestamp with time zone | — | 否 | — |
| next_action_at | timestamp with time zone | — | 是 | — |
| review_due_at | timestamp with time zone | — | 是 | — |
| revision | integer | — | 否 | — |
| opened_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_documen_encounter_id_2d7af03a_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_document_encounter_id_key`：`UNIQUE (encounter_id)`。
- `adc_clinical_document_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_document_responsible_id_7ea038f2_fk_adc_user_id`：`FOREIGN KEY (responsible_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_document_revision_check`：`CHECK ((revision >= 0))`。

索引（含条件唯一索引）：

- `adc_clinical_document_encounter_id_key`：`CREATE UNIQUE INDEX adc_clinical_document_encounter_id_key ON public.adc_clinical_document USING btree (encounter_id)`。
- `adc_clinical_document_pkey`：`CREATE UNIQUE INDEX adc_clinical_document_pkey ON public.adc_clinical_document USING btree (id)`。
- `adc_clinical_document_responsible_id_7ea038f2`：`CREATE INDEX adc_clinical_document_responsible_id_7ea038f2 ON public.adc_clinical_document USING btree (responsible_id)`。
- `document_owner_due_idx`：`CREATE INDEX document_owner_due_idx ON public.adc_clinical_document USING btree (responsible_id, due_at)`。

跨表及历史触发器：

- `document_identity_retained`：`CREATE TRIGGER document_identity_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_document FOR EACH ROW EXECUTE FUNCTION adc_document_identity_guard()`。

## adc_clinical_document_draft

模型：`clinical.ClinicalDocumentDraft`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| document_id | bigint | UK / FK | 否 | `adc_clinical_document.id` |
| base_version_id | bigint | FK | 是 | `adc_clinical_document_version.id` |
| payload | jsonb | — | 否 | — |
| saved_by_id | bigint | FK | 否 | `adc_user.id` |
| saved_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_documen_base_version_id_07a5b37c_fk_adc_clini`：`FOREIGN KEY (base_version_id) REFERENCES adc_clinical_document_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_document_id_f2e53c89_fk_adc_clini`：`FOREIGN KEY (document_id) REFERENCES adc_clinical_document(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_document_draft_document_id_key`：`UNIQUE (document_id)`。
- `adc_clinical_document_draft_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_document_draft_saved_by_id_5303d097_fk_adc_user_id`：`FOREIGN KEY (saved_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_clinical_document_draft_base_version_id_07a5b37c`：`CREATE INDEX adc_clinical_document_draft_base_version_id_07a5b37c ON public.adc_clinical_document_draft USING btree (base_version_id)`。
- `adc_clinical_document_draft_document_id_key`：`CREATE UNIQUE INDEX adc_clinical_document_draft_document_id_key ON public.adc_clinical_document_draft USING btree (document_id)`。
- `adc_clinical_document_draft_pkey`：`CREATE UNIQUE INDEX adc_clinical_document_draft_pkey ON public.adc_clinical_document_draft USING btree (id)`。
- `adc_clinical_document_draft_saved_by_id_5303d097`：`CREATE INDEX adc_clinical_document_draft_saved_by_id_5303d097 ON public.adc_clinical_document_draft USING btree (saved_by_id)`。

跨表及历史触发器：

- `document_draft_identity_retained`：`CREATE TRIGGER document_draft_identity_retained BEFORE INSERT OR UPDATE ON public.adc_clinical_document_draft FOR EACH ROW EXECUTE FUNCTION adc_document_draft_guard()`。

## adc_clinical_document_event

模型：`clinical.ClinicalDocumentEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| document_id | bigint | FK | 否 | `adc_clinical_document.id` |
| version_id | bigint | FK | 是 | `adc_clinical_document_version.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| note | character varying(1000) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_documen_document_id_fb0043a9_fk_adc_clini`：`FOREIGN KEY (document_id) REFERENCES adc_clinical_document(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_version_id_0e56fd51_fk_adc_clini`：`FOREIGN KEY (version_id) REFERENCES adc_clinical_document_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_document_event_actor_id_74d46b39_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_document_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinical_document_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_clinical_document_event_actor_id_74d46b39`：`CREATE INDEX adc_clinical_document_event_actor_id_74d46b39 ON public.adc_clinical_document_event USING btree (actor_id)`。
- `adc_clinical_document_event_document_id_fb0043a9`：`CREATE INDEX adc_clinical_document_event_document_id_fb0043a9 ON public.adc_clinical_document_event USING btree (document_id)`。
- `adc_clinical_document_event_operation_id_key`：`CREATE UNIQUE INDEX adc_clinical_document_event_operation_id_key ON public.adc_clinical_document_event USING btree (operation_id)`。
- `adc_clinical_document_event_pkey`：`CREATE UNIQUE INDEX adc_clinical_document_event_pkey ON public.adc_clinical_document_event USING btree (id)`。
- `adc_clinical_document_event_version_id_0e56fd51`：`CREATE INDEX adc_clinical_document_event_version_id_0e56fd51 ON public.adc_clinical_document_event USING btree (version_id)`。

跨表及历史触发器：

- `document_event_retained`：`CREATE TRIGGER document_event_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_document_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_document_version

模型：`clinical.ClinicalDocumentVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| document_id | bigint | FK | 否 | `adc_clinical_document.id` |
| revision | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_clinical_document_version.id` |
| prior_visit_version_id | bigint | FK | 是 | `adc_clinical_document_version.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| care_record_id | bigint | FK | 是 | `adc_visit_record_version.id` |
| kind | character varying(12) | — | 否 | — |
| content | jsonb | — | 否 | — |
| source_snapshot | jsonb | — | 否 | — |
| source_cursor | character varying(64) | — | 否 | — |
| content_digest | character varying(64) | — | 否 | — |
| confirmed_by_id | bigint | FK | 否 | `adc_user.id` |
| confirmed_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| evidence_kind | character varying(24) | — | 否 | — |
| evidence_reference | character varying(500) | — | 否 | — |
| amendment_reason | character varying(500) | — | 否 | — |
| late_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_clinical_documen_care_record_id_3ad14f9e_fk_adc_visit`：`FOREIGN KEY (care_record_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_confirmed_by_id_ea7af2f6_fk_adc_user_`：`FOREIGN KEY (confirmed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_document_id_334ead6e_fk_adc_clini`：`FOREIGN KEY (document_id) REFERENCES adc_clinical_document(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_previous_id_c218445c_fk_adc_clini`：`FOREIGN KEY (previous_id) REFERENCES adc_clinical_document_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_prior_visit_version__e8dc0604_fk_adc_clini`：`FOREIGN KEY (prior_visit_version_id) REFERENCES adc_clinical_document_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_documen_source_record_id_94fb6fcd_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_document_version_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_document_version_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_clinical_document_version_revision_check`：`CHECK ((revision >= 0))`。
- `archived_document_review`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `document_amendment_reason`：`CHECK (((previous_id IS NULL) OR (NOT ((amendment_reason)::text = ''::text))))`。
- `document_confirmation_time_valid`：`CHECK ((confirmed_at <= recorded_at))`。
- `document_evidence_valid`：`CHECK (((((evidence_kind)::text = 'ACCOUNT_CONFIRMATION'::text) AND ((evidence_reference)::text = ''::text)) OR (((evidence_kind)::text = 'PAPER_REFERENCE'::text) AND (NOT ((evidence_reference)::text = ''::text)))))`。
- `document_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['INITIAL'::character varying, 'FOLLOWUP'::character varying])::text[])))`。
- `document_not_previous_self`：`CHECK ((NOT ((previous_id = id) AND (previous_id IS NOT NULL))))`。
- `document_not_prior_self`：`CHECK ((NOT ((prior_visit_version_id = id) AND (prior_visit_version_id IS NOT NULL))))`。
- `document_previous_required`：`CHECK ((((previous_id IS NULL) AND (revision = 1)) OR ((previous_id IS NOT NULL) AND (revision > 1))))`。
- `document_version_unique`：`UNIQUE (document_id, revision)`。

索引（含条件唯一索引）：

- `adc_clinical_document_version_care_record_id_3ad14f9e`：`CREATE INDEX adc_clinical_document_version_care_record_id_3ad14f9e ON public.adc_clinical_document_version USING btree (care_record_id)`。
- `adc_clinical_document_version_confirmed_by_id_ea7af2f6`：`CREATE INDEX adc_clinical_document_version_confirmed_by_id_ea7af2f6 ON public.adc_clinical_document_version USING btree (confirmed_by_id)`。
- `adc_clinical_document_version_document_id_334ead6e`：`CREATE INDEX adc_clinical_document_version_document_id_334ead6e ON public.adc_clinical_document_version USING btree (document_id)`。
- `adc_clinical_document_version_pkey`：`CREATE UNIQUE INDEX adc_clinical_document_version_pkey ON public.adc_clinical_document_version USING btree (id)`。
- `adc_clinical_document_version_previous_id_key`：`CREATE UNIQUE INDEX adc_clinical_document_version_previous_id_key ON public.adc_clinical_document_version USING btree (previous_id)`。
- `adc_clinical_document_version_prior_visit_version_id_e8dc0604`：`CREATE INDEX adc_clinical_document_version_prior_visit_version_id_e8dc0604 ON public.adc_clinical_document_version USING btree (prior_visit_version_id)`。
- `adc_clinical_document_version_source_record_id_94fb6fcd`：`CREATE INDEX adc_clinical_document_version_source_record_id_94fb6fcd ON public.adc_clinical_document_version USING btree (source_record_id)`。
- `document_version_unique`：`CREATE UNIQUE INDEX document_version_unique ON public.adc_clinical_document_version USING btree (document_id, revision)`。

跨表及历史触发器：

- `archived_document_review`：`CREATE CONSTRAINT TRIGGER archived_document_review AFTER INSERT ON public.adc_clinical_document_version DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_archived_version_requires_review()`。
- `document_version_retained`：`CREATE TRIGGER document_version_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_clinical_document_version FOR EACH ROW EXECUTE FUNCTION adc_document_version_guard()`。

## adc_clinical_draft

模型：`clinical.ClinicalDraft`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| encounter_id | bigint | UK / FK | 否 | `adc_clinical_encounter.id` |
| saved_by_id | bigint | FK | 否 | `adc_user.id` |
| base_record_id | bigint | FK | 是 | `adc_clinical_record_version.id` |
| payload | jsonb | — | 否 | — |
| saved_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_draft_base_record_id_8358bed4_fk_adc_clini`：`FOREIGN KEY (base_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_draft_encounter_id_b7a76721_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_draft_encounter_id_key`：`UNIQUE (encounter_id)`。
- `adc_clinical_draft_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_draft_saved_by_id_4bc77d99_fk_adc_user_id`：`FOREIGN KEY (saved_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_clinical_draft_base_record_id_8358bed4`：`CREATE INDEX adc_clinical_draft_base_record_id_8358bed4 ON public.adc_clinical_draft USING btree (base_record_id)`。
- `adc_clinical_draft_encounter_id_key`：`CREATE UNIQUE INDEX adc_clinical_draft_encounter_id_key ON public.adc_clinical_draft USING btree (encounter_id)`。
- `adc_clinical_draft_pkey`：`CREATE UNIQUE INDEX adc_clinical_draft_pkey ON public.adc_clinical_draft USING btree (id)`。
- `adc_clinical_draft_saved_by_id_4bc77d99`：`CREATE INDEX adc_clinical_draft_saved_by_id_4bc77d99 ON public.adc_clinical_draft USING btree (saved_by_id)`。

跨表及历史触发器：

- `clinical_draft_identity_retained`：`CREATE TRIGGER clinical_draft_identity_retained BEFORE UPDATE ON public.adc_clinical_draft FOR EACH ROW EXECUTE FUNCTION adc_clinical_draft_identity_guard()`。

## adc_clinical_encounter

模型：`clinical.ClinicalEncounter`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | UK / FK | 否 | `adc_visit.id` |
| opened_by_id | bigint | FK | 否 | `adc_user.id` |
| opened_at | timestamp with time zone | — | 否 | — |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_clinical_encounter_opened_by_id_bd5223da_fk_adc_user_id`：`FOREIGN KEY (opened_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_encounter_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_encounter_revision_check`：`CHECK ((revision >= 0))`。
- `adc_clinical_encounter_visit_id_35529a15_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_encounter_visit_id_key`：`UNIQUE (visit_id)`。

索引（含条件唯一索引）：

- `adc_clinical_encounter_opened_by_id_bd5223da`：`CREATE INDEX adc_clinical_encounter_opened_by_id_bd5223da ON public.adc_clinical_encounter USING btree (opened_by_id)`。
- `adc_clinical_encounter_pkey`：`CREATE UNIQUE INDEX adc_clinical_encounter_pkey ON public.adc_clinical_encounter USING btree (id)`。
- `adc_clinical_encounter_visit_id_key`：`CREATE UNIQUE INDEX adc_clinical_encounter_visit_id_key ON public.adc_clinical_encounter USING btree (visit_id)`。

跨表及历史触发器：

- `clinical_encounter_identity_retained`：`CREATE TRIGGER clinical_encounter_identity_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_encounter FOR EACH ROW EXECUTE FUNCTION adc_clinical_encounter_identity_guard()`。

## adc_clinical_history_version

模型：`clinical.ClinicalHistoryVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| revision | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_clinical_history_version.id` |
| source | character varying(16) | — | 否 | — |
| source_visit_id | bigint | FK | 是 | `adc_visit.id` |
| scope_clinic_id | bigint | FK | 是 | `adc_clinic.id` |
| reported_by_id | bigint | FK | 否 | `adc_user.id` |
| medical_status | character varying(16) | — | 否 | — |
| medical_history | character varying(2000) | — | 否 | — |
| medication_status | character varying(16) | — | 否 | — |
| medications | character varying(2000) | — | 否 | — |
| allergy_status | character varying(16) | — | 否 | — |
| reported_allergies | character varying(2000) | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_history_patient_id_1114d72f_fk_adc_patie`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_history_previous_id_039a3420_fk_adc_clini`：`FOREIGN KEY (previous_id) REFERENCES adc_clinical_history_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_history_reported_by_id_ade589cf_fk_adc_user_`：`FOREIGN KEY (reported_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_history_scope_clinic_id_f44cf321_fk_adc_clini`：`FOREIGN KEY (scope_clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_history_source_visit_id_9f4088d6_fk_adc_visit`：`FOREIGN KEY (source_visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_history_version_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_history_version_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_clinical_history_version_revision_check`：`CHECK ((revision >= 0))`。
- `clinical_history_not_previous_self`：`CHECK ((NOT ((previous_id = id) AND (previous_id IS NOT NULL))))`。
- `clinical_history_previous_required`：`CHECK ((((previous_id IS NULL) AND (revision = 1)) OR ((previous_id IS NOT NULL) AND (revision > 1))))`。
- `clinical_history_revision_positive`：`CHECK ((revision >= 1))`。
- `clinical_history_revision_unique`：`UNIQUE NULLS NOT DISTINCT (patient_id, scope_clinic_id, revision)`。
- `clinical_history_source_valid`：`CHECK ((((scope_clinic_id IS NULL) AND ((source)::text = 'SELF'::text) AND (source_visit_id IS NULL)) OR ((scope_clinic_id IS NOT NULL) AND ((source)::text = 'INTERVIEW'::text) AND (source_visit_id IS NOT NULL))))`。
- `clinical_history_states_valid`：`CHECK ((((medical_status)::text = ANY ((ARRAY['UNKNOWN'::character varying, 'REPORTED'::character varying, 'NO_KNOWN'::character varying])::text[])) AND ((medication_status)::text = ANY ((ARRAY['UNKNOWN'::character varying, 'REPORTED'::character varying, 'NO_KNOWN'::character varying])::text[])) AND ((allergy_status)::text = ANY ((ARRAY['UNKNOWN'::character varying, 'REPORTED'::character varying, 'NO_KNOWN'::character varying])::text[]))))`。

索引（含条件唯一索引）：

- `adc_clinical_history_version_patient_id_1114d72f`：`CREATE INDEX adc_clinical_history_version_patient_id_1114d72f ON public.adc_clinical_history_version USING btree (patient_id)`。
- `adc_clinical_history_version_pkey`：`CREATE UNIQUE INDEX adc_clinical_history_version_pkey ON public.adc_clinical_history_version USING btree (id)`。
- `adc_clinical_history_version_previous_id_key`：`CREATE UNIQUE INDEX adc_clinical_history_version_previous_id_key ON public.adc_clinical_history_version USING btree (previous_id)`。
- `adc_clinical_history_version_reported_by_id_ade589cf`：`CREATE INDEX adc_clinical_history_version_reported_by_id_ade589cf ON public.adc_clinical_history_version USING btree (reported_by_id)`。
- `adc_clinical_history_version_scope_clinic_id_f44cf321`：`CREATE INDEX adc_clinical_history_version_scope_clinic_id_f44cf321 ON public.adc_clinical_history_version USING btree (scope_clinic_id)`。
- `adc_clinical_history_version_source_visit_id_9f4088d6`：`CREATE INDEX adc_clinical_history_version_source_visit_id_9f4088d6 ON public.adc_clinical_history_version USING btree (source_visit_id)`。
- `clinical_history_revision_unique`：`CREATE UNIQUE INDEX clinical_history_revision_unique ON public.adc_clinical_history_version USING btree (patient_id, scope_clinic_id, revision) NULLS NOT DISTINCT`。

跨表及历史触发器：

- `clinical_reported_history_retained`：`CREATE TRIGGER clinical_reported_history_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_history_version FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_recall

模型：`clinical.RecallEpisode`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| instruction_id | bigint | UK / FK | 否 | `adc_next_visit_instruction.id` |
| owner_id | bigint | FK | 否 | `adc_user.id` |
| followup_due_at | timestamp with time zone | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| opened_by_id | bigint | FK | 否 | `adc_user.id` |
| opened_at | timestamp with time zone | — | 否 | — |
| completed_at | timestamp with time zone | — | 是 | — |
| completion_record_id | bigint | FK | 是 | `adc_clinical_record_version.id` |
| completion_performed_id | bigint | FK | 是 | `adc_performed_procedure.id` |

数据库约束：

- `adc_clinical_recall_completion_performed_c5a9e5ae_fk_adc_perfo`：`FOREIGN KEY (completion_performed_id) REFERENCES adc_performed_procedure(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_completion_record_id_7d1e3687_fk_adc_clini`：`FOREIGN KEY (completion_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_instruction_id_cee3d747_fk_adc_next_`：`FOREIGN KEY (instruction_id) REFERENCES adc_next_visit_instruction(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_instruction_id_key`：`UNIQUE (instruction_id)`。
- `adc_clinical_recall_opened_by_id_6510feda_fk_adc_user_id`：`FOREIGN KEY (opened_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_owner_id_c198b0c5_fk_adc_user_id`：`FOREIGN KEY (owner_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_recall_revision_check`：`CHECK ((revision >= 0))`。
- `clinical_recall_completion_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `clinical_recall_completion_evidence`：`CHECK ((((completed_at IS NOT NULL) AND ((state)::text = 'COMPLETED'::text) AND (((completion_performed_id IS NULL) AND (completion_record_id IS NOT NULL)) OR ((completion_performed_id IS NOT NULL) AND (completion_record_id IS NULL)))) OR ((NOT ((state)::text = 'COMPLETED'::text)) AND (completed_at IS NULL) AND (completion_performed_id IS NULL) AND (completion_record_id IS NULL))))`。
- `clinical_recall_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['OPEN'::character varying, 'REVIEW'::character varying, 'COMPLETED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_clinical_recall_completion_performed_id_c5a9e5ae`：`CREATE INDEX adc_clinical_recall_completion_performed_id_c5a9e5ae ON public.adc_clinical_recall USING btree (completion_performed_id)`。
- `adc_clinical_recall_completion_record_id_7d1e3687`：`CREATE INDEX adc_clinical_recall_completion_record_id_7d1e3687 ON public.adc_clinical_recall USING btree (completion_record_id)`。
- `adc_clinical_recall_instruction_id_key`：`CREATE UNIQUE INDEX adc_clinical_recall_instruction_id_key ON public.adc_clinical_recall USING btree (instruction_id)`。
- `adc_clinical_recall_opened_by_id_6510feda`：`CREATE INDEX adc_clinical_recall_opened_by_id_6510feda ON public.adc_clinical_recall USING btree (opened_by_id)`。
- `adc_clinical_recall_owner_id_c198b0c5`：`CREATE INDEX adc_clinical_recall_owner_id_c198b0c5 ON public.adc_clinical_recall USING btree (owner_id)`。
- `adc_clinical_recall_pkey`：`CREATE UNIQUE INDEX adc_clinical_recall_pkey ON public.adc_clinical_recall USING btree (id)`。

跨表及历史触发器：

- `clinical_recall_completion_consistency`：`CREATE CONSTRAINT TRIGGER clinical_recall_completion_consistency AFTER INSERT OR UPDATE ON public.adc_clinical_recall DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_recall_completion()`。
- `clinical_recall_identity_retained`：`CREATE TRIGGER clinical_recall_identity_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_recall FOR EACH ROW EXECUTE FUNCTION adc_recall_identity_guard()`。

## adc_clinical_recall_event

模型：`clinical.RecallEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| episode_id | bigint | FK | 否 | `adc_clinical_recall.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| action | character varying(32) | — | 否 | — |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_recall__episode_id_d3bae0da_fk_adc_clini`：`FOREIGN KEY (episode_id) REFERENCES adc_clinical_recall(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_event_actor_id_dc0840fc_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_recall_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinical_recall_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_clinical_recall_event_actor_id_dc0840fc`：`CREATE INDEX adc_clinical_recall_event_actor_id_dc0840fc ON public.adc_clinical_recall_event USING btree (actor_id)`。
- `adc_clinical_recall_event_episode_id_d3bae0da`：`CREATE INDEX adc_clinical_recall_event_episode_id_d3bae0da ON public.adc_clinical_recall_event USING btree (episode_id)`。
- `adc_clinical_recall_event_operation_id_key`：`CREATE UNIQUE INDEX adc_clinical_recall_event_operation_id_key ON public.adc_clinical_recall_event USING btree (operation_id)`。
- `adc_clinical_recall_event_pkey`：`CREATE UNIQUE INDEX adc_clinical_recall_event_pkey ON public.adc_clinical_recall_event USING btree (id)`。

跨表及历史触发器：

- `clinical_recall_event_retained`：`CREATE TRIGGER clinical_recall_event_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_recall_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_record_event

模型：`clinical.ClinicalRecordEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| encounter_id | bigint | FK | 是 | `adc_clinical_encounter.id` |
| history_id | bigint | FK | 是 | `adc_clinical_history_version.id` |
| record_id | bigint | FK | 是 | `adc_clinical_record_version.id` |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_record__encounter_id_8e793a9c_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record__history_id_5edd1fc8_fk_adc_clini`：`FOREIGN KEY (history_id) REFERENCES adc_clinical_history_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record__record_id_df7f718b_fk_adc_clini`：`FOREIGN KEY (record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record_event_actor_id_71e3e837_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinical_record_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_clinical_record_event_actor_id_71e3e837`：`CREATE INDEX adc_clinical_record_event_actor_id_71e3e837 ON public.adc_clinical_record_event USING btree (actor_id)`。
- `adc_clinical_record_event_encounter_id_8e793a9c`：`CREATE INDEX adc_clinical_record_event_encounter_id_8e793a9c ON public.adc_clinical_record_event USING btree (encounter_id)`。
- `adc_clinical_record_event_history_id_5edd1fc8`：`CREATE INDEX adc_clinical_record_event_history_id_5edd1fc8 ON public.adc_clinical_record_event USING btree (history_id)`。
- `adc_clinical_record_event_operation_id_key`：`CREATE UNIQUE INDEX adc_clinical_record_event_operation_id_key ON public.adc_clinical_record_event USING btree (operation_id)`。
- `adc_clinical_record_event_pkey`：`CREATE UNIQUE INDEX adc_clinical_record_event_pkey ON public.adc_clinical_record_event USING btree (id)`。
- `adc_clinical_record_event_record_id_df7f718b`：`CREATE INDEX adc_clinical_record_event_record_id_df7f718b ON public.adc_clinical_record_event USING btree (record_id)`。

跨表及历史触发器：

- `clinical_record_event_retained`：`CREATE TRIGGER clinical_record_event_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_record_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_record_version

模型：`clinical.ClinicalRecordVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| encounter_id | bigint | FK | 否 | `adc_clinical_encounter.id` |
| revision | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_clinical_record_version.id` |
| history_id | bigint | FK | 是 | `adc_clinical_history_version.id` |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| observed_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| chief_complaint | character varying(2000) | — | 否 | — |
| examination | character varying(4000) | — | 否 | — |
| history_review | character varying(16) | — | 否 | — |
| history_assessment | character varying(2000) | — | 否 | — |
| history_cursor | character varying(64) | — | 否 | — |
| history_discrepancy | character varying(2000) | — | 否 | — |
| dentition | character varying(16) | — | 否 | — |
| amendment_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_clinical_record__encounter_id_fbdd5948_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record__history_id_8db92521_fk_adc_clini`：`FOREIGN KEY (history_id) REFERENCES adc_clinical_history_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record__previous_id_8e7c29b5_fk_adc_clini`：`FOREIGN KEY (previous_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record__recorded_by_id_93818125_fk_adc_user_`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_record_version_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_record_version_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_clinical_record_version_revision_check`：`CHECK ((revision >= 0))`。
- `archived_record_review`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `clinical_dentition_valid`：`CHECK (((dentition)::text = ANY ((ARRAY['UNASSESSED'::character varying, 'PERMANENT'::character varying, 'PRIMARY'::character varying, 'MIXED'::character varying])::text[])))`。
- `clinical_history_review_consistent`：`CHECK ((((history_id IS NOT NULL) AND ((history_review)::text = 'REVIEWED'::text)) OR ((history_id IS NULL) AND ((history_review)::text = 'UNAVAILABLE'::text))))`。
- `clinical_observation_not_future`：`CHECK ((observed_at <= recorded_at))`。
- `clinical_record_amendment_reason`：`CHECK (((previous_id IS NULL) OR (NOT ((amendment_reason)::text = ''::text))))`。
- `clinical_record_not_previous_self`：`CHECK ((NOT ((previous_id = id) AND (previous_id IS NOT NULL))))`。
- `clinical_record_previous_required`：`CHECK ((((previous_id IS NULL) AND (revision = 1)) OR ((previous_id IS NOT NULL) AND (revision > 1))))`。
- `clinical_record_revision_positive`：`CHECK ((revision >= 1))`。
- `clinical_record_revision_unique`：`UNIQUE (encounter_id, revision)`。

索引（含条件唯一索引）：

- `adc_clinical_record_version_encounter_id_fbdd5948`：`CREATE INDEX adc_clinical_record_version_encounter_id_fbdd5948 ON public.adc_clinical_record_version USING btree (encounter_id)`。
- `adc_clinical_record_version_history_id_8db92521`：`CREATE INDEX adc_clinical_record_version_history_id_8db92521 ON public.adc_clinical_record_version USING btree (history_id)`。
- `adc_clinical_record_version_pkey`：`CREATE UNIQUE INDEX adc_clinical_record_version_pkey ON public.adc_clinical_record_version USING btree (id)`。
- `adc_clinical_record_version_previous_id_key`：`CREATE UNIQUE INDEX adc_clinical_record_version_previous_id_key ON public.adc_clinical_record_version USING btree (previous_id)`。
- `adc_clinical_record_version_recorded_by_id_93818125`：`CREATE INDEX adc_clinical_record_version_recorded_by_id_93818125 ON public.adc_clinical_record_version USING btree (recorded_by_id)`。
- `clinical_record_revision_unique`：`CREATE UNIQUE INDEX clinical_record_revision_unique ON public.adc_clinical_record_version USING btree (encounter_id, revision)`。

跨表及历史触发器：

- `archived_record_review`：`CREATE CONSTRAINT TRIGGER archived_record_review AFTER INSERT ON public.adc_clinical_record_version DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_archived_version_requires_review()`。
- `clinical_record_version_retained`：`CREATE TRIGGER clinical_record_version_retained BEFORE DELETE OR UPDATE ON public.adc_clinical_record_version FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_referral

模型：`clinical.ClinicalReferral`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| source_visit_id | bigint | FK | 否 | `adc_visit.id` |
| source_record_id | bigint | FK | 是 | `adc_visit_record_version.id` |
| source_clinical_record_id | bigint | FK | 是 | `adc_clinical_record_version.id` |
| source_clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| destination_clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| destination_service_id | bigint | FK | 是 | `adc_booking_service.id` |
| receiver_id | bigint | FK | 否 | `adc_user.id` |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| consent_basis | character varying(24) | — | 否 | — |
| consent_reference | character varying(160) | — | 否 | — |
| purpose | character varying(500) | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| state | character varying(24) | — | 否 | — |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_clinical_referra_destination_clinic_i_2c2506d3_fk_adc_clini`：`FOREIGN KEY (destination_clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referra_destination_service__3725cf8b_fk_adc_booki`：`FOREIGN KEY (destination_service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referra_source_clinic_id_7a27a76e_fk_adc_clini`：`FOREIGN KEY (source_clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referra_source_clinical_reco_1f226ba6_fk_adc_clini`：`FOREIGN KEY (source_clinical_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referra_source_record_id_12f06e1f_fk_adc_visit`：`FOREIGN KEY (source_record_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referral_created_by_id_c2b34095_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referral_patient_id_ba652d3f_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referral_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_referral_receiver_id_4066029e_fk_adc_user_id`：`FOREIGN KEY (receiver_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referral_revision_check`：`CHECK ((revision >= 0))`。
- `adc_clinical_referral_source_visit_id_bb429916_fk_adc_visit_id`：`FOREIGN KEY (source_visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `referral_consent_valid`：`CHECK (((consent_basis)::text = ANY ((ARRAY['PATIENT'::character varying, 'LEGAL_REPRESENTATIVE'::character varying])::text[])))`。
- `referral_distinct_clinics`：`CHECK ((NOT (source_clinic_id = destination_clinic_id)))`。
- `referral_single_record_source`：`CHECK (((source_record_id IS NULL) OR (source_clinical_record_id IS NULL)))`。
- `referral_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['REQUESTED'::character varying, 'IDENTITY_CONFIRMED'::character varying, 'IDENTITY_DISPUTED'::character varying, 'ACCEPTED'::character varying, 'DECLINED'::character varying, 'WITHDRAWN'::character varying, 'REVOKED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_clinical_referral_created_by_id_c2b34095`：`CREATE INDEX adc_clinical_referral_created_by_id_c2b34095 ON public.adc_clinical_referral USING btree (created_by_id)`。
- `adc_clinical_referral_destination_clinic_id_2c2506d3`：`CREATE INDEX adc_clinical_referral_destination_clinic_id_2c2506d3 ON public.adc_clinical_referral USING btree (destination_clinic_id)`。
- `adc_clinical_referral_destination_service_id_3725cf8b`：`CREATE INDEX adc_clinical_referral_destination_service_id_3725cf8b ON public.adc_clinical_referral USING btree (destination_service_id)`。
- `adc_clinical_referral_patient_id_ba652d3f`：`CREATE INDEX adc_clinical_referral_patient_id_ba652d3f ON public.adc_clinical_referral USING btree (patient_id)`。
- `adc_clinical_referral_pkey`：`CREATE UNIQUE INDEX adc_clinical_referral_pkey ON public.adc_clinical_referral USING btree (id)`。
- `adc_clinical_referral_receiver_id_4066029e`：`CREATE INDEX adc_clinical_referral_receiver_id_4066029e ON public.adc_clinical_referral USING btree (receiver_id)`。
- `adc_clinical_referral_source_clinic_id_7a27a76e`：`CREATE INDEX adc_clinical_referral_source_clinic_id_7a27a76e ON public.adc_clinical_referral USING btree (source_clinic_id)`。
- `adc_clinical_referral_source_clinical_record_id_1f226ba6`：`CREATE INDEX adc_clinical_referral_source_clinical_record_id_1f226ba6 ON public.adc_clinical_referral USING btree (source_clinical_record_id)`。
- `adc_clinical_referral_source_record_id_12f06e1f`：`CREATE INDEX adc_clinical_referral_source_record_id_12f06e1f ON public.adc_clinical_referral USING btree (source_record_id)`。
- `adc_clinical_referral_source_visit_id_bb429916`：`CREATE INDEX adc_clinical_referral_source_visit_id_bb429916 ON public.adc_clinical_referral USING btree (source_visit_id)`。

跨表及历史触发器：

- `referral_source_history`：`CREATE TRIGGER referral_source_history BEFORE DELETE OR UPDATE ON public.adc_clinical_referral FOR EACH ROW EXECUTE FUNCTION adc_clinical_source_guard()`。

## adc_clinical_referral_event

模型：`clinical.ClinicalReferralEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| referral_id | bigint | FK | 否 | `adc_clinical_referral.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| prior_state | character varying(24) | — | 否 | — |
| resulting_state | character varying(24) | — | 否 | — |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_referra_referral_id_1ab72443_fk_adc_clini`：`FOREIGN KEY (referral_id) REFERENCES adc_clinical_referral(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referral_event_actor_id_4a660bff_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_referral_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_clinical_referral_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_clinical_referral_event_actor_id_4a660bff`：`CREATE INDEX adc_clinical_referral_event_actor_id_4a660bff ON public.adc_clinical_referral_event USING btree (actor_id)`。
- `adc_clinical_referral_event_operation_id_key`：`CREATE UNIQUE INDEX adc_clinical_referral_event_operation_id_key ON public.adc_clinical_referral_event USING btree (operation_id)`。
- `adc_clinical_referral_event_pkey`：`CREATE UNIQUE INDEX adc_clinical_referral_event_pkey ON public.adc_clinical_referral_event USING btree (id)`。
- `adc_clinical_referral_event_referral_id_1ab72443`：`CREATE INDEX adc_clinical_referral_event_referral_id_1ab72443 ON public.adc_clinical_referral_event USING btree (referral_id)`。

跨表及历史触发器：

- `clinical_referral_history`：`CREATE TRIGGER clinical_referral_history BEFORE DELETE OR UPDATE ON public.adc_clinical_referral_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_clinical_reviewer

模型：`clinical.ClinicalReviewerAppointment`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| reference | character varying(160) | — | 否 | — |
| valid_from | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| is_active | boolean | — | 否 | — |
| can_review_archives | boolean | — | 否 | — |
| can_review_copies | boolean | — | 否 | — |
| revision | integer | — | 否 | — |
| appointed_by_id | bigint | FK | 否 | `adc_user.id` |
| appointed_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_clinical_reviewer_appointed_by_id_4a315e2c_fk_adc_user_id`：`FOREIGN KEY (appointed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_reviewer_clinic_id_1a1f3592_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_clinical_reviewer_pkey`：`PRIMARY KEY (id)`。
- `adc_clinical_reviewer_revision_check`：`CHECK ((revision >= 0))`。
- `adc_clinical_reviewer_user_id_c0da74bc_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `clinical_reviewer_clinic_unique`：`UNIQUE (user_id, clinic_id)`。
- `clinical_reviewer_interval`：`CHECK ((valid_until > valid_from))`。

索引（含条件唯一索引）：

- `adc_clinical_reviewer_appointed_by_id_4a315e2c`：`CREATE INDEX adc_clinical_reviewer_appointed_by_id_4a315e2c ON public.adc_clinical_reviewer USING btree (appointed_by_id)`。
- `adc_clinical_reviewer_clinic_id_1a1f3592`：`CREATE INDEX adc_clinical_reviewer_clinic_id_1a1f3592 ON public.adc_clinical_reviewer USING btree (clinic_id)`。
- `adc_clinical_reviewer_pkey`：`CREATE UNIQUE INDEX adc_clinical_reviewer_pkey ON public.adc_clinical_reviewer USING btree (id)`。
- `adc_clinical_reviewer_user_id_c0da74bc`：`CREATE INDEX adc_clinical_reviewer_user_id_c0da74bc ON public.adc_clinical_reviewer USING btree (user_id)`。
- `clinical_reviewer_clinic_unique`：`CREATE UNIQUE INDEX clinical_reviewer_clinic_unique ON public.adc_clinical_reviewer USING btree (user_id, clinic_id)`。

跨表及历史触发器：

- `clinical_reviewer_retained`：`CREATE TRIGGER clinical_reviewer_retained BEFORE DELETE ON public.adc_clinical_reviewer FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_consent_event

模型：`clinical.ConsentEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| consent_id | bigint | FK | 否 | `adc_medical_consent.id` |
| version_id | bigint | FK | 否 | `adc_consent_version.id` |
| sequence | integer | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| self_access_id | bigint | FK | 是 | `adc_patient_access.id` |
| proxy_version_id | bigint | FK | 是 | `adc_medical_proxy_version.id` |
| action | character varying(12) | — | 否 | — |
| source | character varying(20) | — | 否 | — |
| text | character varying(2000) | — | 否 | — |
| reference | character varying(500) | — | 否 | — |
| occurred_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| reply_to_id | bigint | UK / FK | 是 | `adc_consent_event.id` |

数据库约束：

- `adc_consent_event_actor_id_e4390185_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_event_consent_id_ac81da84_fk_adc_medical_consent_id`：`FOREIGN KEY (consent_id) REFERENCES adc_medical_consent(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_consent_event_pkey`：`PRIMARY KEY (id)`。
- `adc_consent_event_proxy_version_id_281aacbf_fk_adc_medic`：`FOREIGN KEY (proxy_version_id) REFERENCES adc_medical_proxy_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_event_reply_to_id_b9795cda_fk_adc_consent_event_id`：`FOREIGN KEY (reply_to_id) REFERENCES adc_consent_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_event_reply_to_id_key`：`UNIQUE (reply_to_id)`。
- `adc_consent_event_self_access_id_2f918175_fk_adc_patie`：`FOREIGN KEY (self_access_id) REFERENCES adc_patient_access(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_event_sequence_check`：`CHECK ((sequence >= 0))`。
- `adc_consent_event_version_id_927fdde9_fk_adc_consent_version_id`：`FOREIGN KEY (version_id) REFERENCES adc_consent_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `consent_event_action`：`CHECK (((action)::text = ANY ((ARRAY['PUBLISHED'::character varying, 'QUESTION'::character varying, 'ANSWER'::character varying, 'AGREED'::character varying, 'DECLINED'::character varying, 'DEFERRED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。
- `consent_event_positive`：`CHECK ((sequence >= 1))`。
- `consent_event_sequence`：`UNIQUE (consent_id, sequence)`。
- `consent_event_source`：`CHECK (((source)::text = ANY ((ARRAY['DOCTOR_ACCOUNT'::character varying, 'SELF_ACCOUNT'::character varying, 'PROXY_ACCOUNT'::character varying, 'PAPER_REFERENCE'::character varying])::text[])))`。
- `consent_self_basis`：`CHECK ((((self_access_id IS NOT NULL) AND ((source)::text = 'SELF_ACCOUNT'::text)) OR ((NOT ((source)::text = 'SELF_ACCOUNT'::text)) AND (self_access_id IS NULL))))`。

索引（含条件唯一索引）：

- `adc_consent_event_actor_id_e4390185`：`CREATE INDEX adc_consent_event_actor_id_e4390185 ON public.adc_consent_event USING btree (actor_id)`。
- `adc_consent_event_consent_id_ac81da84`：`CREATE INDEX adc_consent_event_consent_id_ac81da84 ON public.adc_consent_event USING btree (consent_id)`。
- `adc_consent_event_operation_id_key`：`CREATE UNIQUE INDEX adc_consent_event_operation_id_key ON public.adc_consent_event USING btree (operation_id)`。
- `adc_consent_event_pkey`：`CREATE UNIQUE INDEX adc_consent_event_pkey ON public.adc_consent_event USING btree (id)`。
- `adc_consent_event_proxy_version_id_281aacbf`：`CREATE INDEX adc_consent_event_proxy_version_id_281aacbf ON public.adc_consent_event USING btree (proxy_version_id)`。
- `adc_consent_event_reply_to_id_key`：`CREATE UNIQUE INDEX adc_consent_event_reply_to_id_key ON public.adc_consent_event USING btree (reply_to_id)`。
- `adc_consent_event_self_access_id_2f918175`：`CREATE INDEX adc_consent_event_self_access_id_2f918175 ON public.adc_consent_event USING btree (self_access_id)`。
- `adc_consent_event_version_id_927fdde9`：`CREATE INDEX adc_consent_event_version_id_927fdde9 ON public.adc_consent_event USING btree (version_id)`。
- `consent_event_sequence`：`CREATE UNIQUE INDEX consent_event_sequence ON public.adc_consent_event USING btree (consent_id, sequence)`。

跨表及历史触发器：

- `consent_event_retained`：`CREATE TRIGGER consent_event_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_consent_event FOR EACH ROW EXECUTE FUNCTION adc_consent_event_guard()`。

## adc_consent_version

模型：`clinical.ConsentVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| signer_kind | character varying(8) | — | 否 | — |
| proxy_version_id | bigint | FK | 是 | `adc_medical_proxy_version.id` |
| consent_id | bigint | FK | 否 | `adc_medical_consent.id` |
| revision | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_consent_version.id` |
| step_version_id | bigint | FK | 否 | `adc_plan_step_version.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| identity_reference | character varying(500) | — | 否 | — |
| patient_snapshot | jsonb | — | 否 | — |
| scope_digest | character varying(64) | — | 否 | — |
| amendment_reason | character varying(500) | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_consent_version_consent_id_4c53ea83_fk_adc_medic`：`FOREIGN KEY (consent_id) REFERENCES adc_medical_consent(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_version_pkey`：`PRIMARY KEY (id)`。
- `adc_consent_version_prepared_by_id_55a5972f_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_version_previous_id_d552a0f5_fk_adc_conse`：`FOREIGN KEY (previous_id) REFERENCES adc_consent_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_version_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_consent_version_proxy_version_id_19a6ea7f_fk_adc_medic`：`FOREIGN KEY (proxy_version_id) REFERENCES adc_medical_proxy_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_version_revision_check`：`CHECK ((revision >= 0))`。
- `adc_consent_version_source_record_id_9e9c6c72_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_consent_version_step_version_id_169724bd_fk_adc_plan_`：`FOREIGN KEY (step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `consent_signer_basis`：`CHECK ((((proxy_version_id IS NULL) AND ((signer_kind)::text = 'SELF'::text)) OR ((proxy_version_id IS NOT NULL) AND ((signer_kind)::text = 'PROXY'::text))))`。
- `consent_version_number`：`UNIQUE (consent_id, revision)`。
- `consent_version_positive`：`CHECK ((revision >= 1))`。

索引（含条件唯一索引）：

- `adc_consent_version_consent_id_4c53ea83`：`CREATE INDEX adc_consent_version_consent_id_4c53ea83 ON public.adc_consent_version USING btree (consent_id)`。
- `adc_consent_version_pkey`：`CREATE UNIQUE INDEX adc_consent_version_pkey ON public.adc_consent_version USING btree (id)`。
- `adc_consent_version_prepared_by_id_55a5972f`：`CREATE INDEX adc_consent_version_prepared_by_id_55a5972f ON public.adc_consent_version USING btree (prepared_by_id)`。
- `adc_consent_version_previous_id_key`：`CREATE UNIQUE INDEX adc_consent_version_previous_id_key ON public.adc_consent_version USING btree (previous_id)`。
- `adc_consent_version_proxy_version_id_19a6ea7f`：`CREATE INDEX adc_consent_version_proxy_version_id_19a6ea7f ON public.adc_consent_version USING btree (proxy_version_id)`。
- `adc_consent_version_source_record_id_9e9c6c72`：`CREATE INDEX adc_consent_version_source_record_id_9e9c6c72 ON public.adc_consent_version USING btree (source_record_id)`。
- `adc_consent_version_step_version_id_169724bd`：`CREATE INDEX adc_consent_version_step_version_id_169724bd ON public.adc_consent_version USING btree (step_version_id)`。
- `consent_version_number`：`CREATE UNIQUE INDEX consent_version_number ON public.adc_consent_version USING btree (consent_id, revision)`。

跨表及历史触发器：

- `consent_version_retained`：`CREATE TRIGGER consent_version_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_consent_version FOR EACH ROW EXECUTE FUNCTION adc_consent_version_guard()`。

## adc_coordination_task

模型：`coordination.CoordinationTask`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| slot_id | bigint | FK | 否 | `adc_availability_slot.id` |
| purpose | character varying(12) | — | 否 | — |
| opening_reason | character varying(24) | — | 否 | — |
| creation_operation | uuid | UK | 否 | — |
| state | character varying(12) | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| assignee_id | bigint | FK | 是 | `adc_user.id` |
| due_at | timestamp with time zone | — | 是 | — |
| submitted_by_id | bigint | FK | 是 | `adc_user.id` |
| submitted_at | timestamp with time zone | — | 是 | — |
| submitted_digest | character varying(64) | — | 否 | — |
| closed_by_id | bigint | FK | 是 | `adc_user.id` |
| closed_at | timestamp with time zone | — | 是 | — |
| revision | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_coordination_tas_slot_id_90ab0e4e_fk_adc_avail`：`FOREIGN KEY (slot_id) REFERENCES adc_availability_slot(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_coordination_task_assignee_id_b1e859b2_fk_adc_user_id`：`FOREIGN KEY (assignee_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_coordination_task_closed_by_id_9b574b07_fk_adc_user_id`：`FOREIGN KEY (closed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_coordination_task_created_by_id_78b2c445_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_coordination_task_creation_operation_key`：`UNIQUE (creation_operation)`。
- `adc_coordination_task_pkey`：`PRIMARY KEY (id)`。
- `adc_coordination_task_revision_check`：`CHECK ((revision >= 0))`。
- `adc_coordination_task_submitted_by_id_bc23e4df_fk_adc_user_id`：`FOREIGN KEY (submitted_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `coord_task_close_valid`：`CHECK ((((closed_at IS NOT NULL) AND (closed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['CLOSED'::character varying, 'CANCELLED'::character varying])::text[]))) OR ((NOT ((state)::text = ANY ((ARRAY['CLOSED'::character varying, 'CANCELLED'::character varying])::text[]))) AND (closed_at IS NULL) AND (closed_by_id IS NULL))))`。
- `coord_task_owner_valid`：`CHECK ((((assignee_id IS NULL) AND ((state)::text = 'OPEN'::text)) OR ((assignee_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['IN_PROGRESS'::character varying, 'READY'::character varying, 'CLOSED'::character varying])::text[]))) OR ((state)::text = 'CANCELLED'::text)))`。
- `coord_task_purpose_valid`：`CHECK (((purpose)::text = ANY ((ARRAY['DEACTIVATE'::character varying, 'REPLACE'::character varying])::text[])))`。
- `coord_task_reason_valid`：`CHECK (((opening_reason)::text = ANY ((ARRAY['PLAN_CHANGE'::character varying, 'STAFF_UNAVAILABLE'::character varying])::text[])))`。
- `coord_task_separate_review`：`CHECK (((NOT ((state)::text = 'CLOSED'::text)) OR (NOT ((closed_by_id = submitted_by_id) AND (closed_by_id IS NOT NULL) AND (submitted_by_id IS NOT NULL)))))`。
- `coord_task_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['OPEN'::character varying, 'IN_PROGRESS'::character varying, 'READY'::character varying, 'CLOSED'::character varying, 'CANCELLED'::character varying])::text[])))`。
- `coord_task_submit_owner`：`CHECK (((NOT ((state)::text = ANY ((ARRAY['READY'::character varying, 'CLOSED'::character varying])::text[]))) OR (submitted_by_id = assignee_id)))`。
- `coord_task_submit_valid`：`CHECK (((((state)::text = ANY ((ARRAY['READY'::character varying, 'CLOSED'::character varying])::text[])) AND (submitted_at IS NOT NULL) AND (submitted_by_id IS NOT NULL) AND (NOT ((submitted_digest)::text = ''::text))) OR ((NOT ((state)::text = ANY ((ARRAY['READY'::character varying, 'CLOSED'::character varying])::text[]))) AND (submitted_at IS NULL) AND (submitted_by_id IS NULL) AND ((submitted_digest)::text = ''::text))))`。

索引（含条件唯一索引）：

- `adc_coordination_task_assignee_id_b1e859b2`：`CREATE INDEX adc_coordination_task_assignee_id_b1e859b2 ON public.adc_coordination_task USING btree (assignee_id)`。
- `adc_coordination_task_closed_by_id_9b574b07`：`CREATE INDEX adc_coordination_task_closed_by_id_9b574b07 ON public.adc_coordination_task USING btree (closed_by_id)`。
- `adc_coordination_task_created_by_id_78b2c445`：`CREATE INDEX adc_coordination_task_created_by_id_78b2c445 ON public.adc_coordination_task USING btree (created_by_id)`。
- `adc_coordination_task_creation_operation_key`：`CREATE UNIQUE INDEX adc_coordination_task_creation_operation_key ON public.adc_coordination_task USING btree (creation_operation)`。
- `adc_coordination_task_pkey`：`CREATE UNIQUE INDEX adc_coordination_task_pkey ON public.adc_coordination_task USING btree (id)`。
- `adc_coordination_task_slot_id_90ab0e4e`：`CREATE INDEX adc_coordination_task_slot_id_90ab0e4e ON public.adc_coordination_task USING btree (slot_id)`。
- `adc_coordination_task_submitted_by_id_bc23e4df`：`CREATE INDEX adc_coordination_task_submitted_by_id_bc23e4df ON public.adc_coordination_task USING btree (submitted_by_id)`。
- `coord_task_one_active_slot`：`CREATE UNIQUE INDEX coord_task_one_active_slot ON public.adc_coordination_task USING btree (slot_id) WHERE ((state)::text = ANY ((ARRAY['OPEN'::character varying, 'IN_PROGRESS'::character varying, 'READY'::character varying])::text[]))`。
- `coord_task_queue_idx`：`CREATE INDEX coord_task_queue_idx ON public.adc_coordination_task USING btree (state, created_at)`。

跨表及历史触发器：

- `coordination_task_history_guard`：`CREATE TRIGGER coordination_task_history_guard BEFORE DELETE OR UPDATE ON public.adc_coordination_task FOR EACH ROW EXECUTE FUNCTION adc_protect_coord_task()`。

## adc_correction_request

模型：`care.CorrectionRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| kind | character varying(24) | — | 否 | — |
| base_record_version_id | bigint | FK | 是 | `adc_visit_record_version.id` |
| expected_visit_lock_version | integer | — | 否 | — |
| requester_id | bigint | FK | 否 | `adc_user.id` |
| reviewer_id | bigint | FK | 是 | `adc_user.id` |
| dentist_confirmed_by_id | bigint | FK | 是 | `adc_user.id` |
| status | character varying(12) | — | 否 | — |
| reason | text | — | 否 | — |
| proposed_change | jsonb | — | 否 | — |
| requested_at | timestamp with time zone | — | 否 | — |
| applied_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_correction_reque_base_record_version__78f4237e_fk_adc_visit`：`FOREIGN KEY (base_record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_correction_reque_dentist_confirmed_by_4783661f_fk_adc_user_`：`FOREIGN KEY (dentist_confirmed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_correction_request_expected_visit_lock_version_check`：`CHECK ((expected_visit_lock_version >= 0))`。
- `adc_correction_request_pkey`：`PRIMARY KEY (id)`。
- `adc_correction_request_requester_id_4e899b38_fk_adc_user_id`：`FOREIGN KEY (requester_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_correction_request_reviewer_id_6ab618bf_fk_adc_user_id`：`FOREIGN KEY (reviewer_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_correction_request_visit_id_8b8fcf3e_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `correction_applied_metadata`：`CHECK ((((applied_at IS NOT NULL) AND (reviewer_id IS NOT NULL) AND ((status)::text = 'APPLIED'::text)) OR ((NOT ((status)::text = 'APPLIED'::text)) AND (applied_at IS NULL))))`。
- `correction_base_required`：`CHECK ((((base_record_version_id IS NULL) AND ((kind)::text = 'APPOINTMENT_STATUS'::text)) OR ((base_record_version_id IS NOT NULL) AND ((kind)::text = 'RECORD_CONTENT'::text))))`。
- `correction_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['APPOINTMENT_STATUS'::character varying, 'RECORD_CONTENT'::character varying])::text[])))`。
- `correction_no_self_approval`：`CHECK ((NOT ((requester_id = reviewer_id) AND (reviewer_id IS NOT NULL))))`。
- `correction_status_valid`：`CHECK (((status)::text = ANY ((ARRAY['OPEN'::character varying, 'APPLIED'::character varying, 'REJECTED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_correction_request_base_record_version_id_78f4237e`：`CREATE INDEX adc_correction_request_base_record_version_id_78f4237e ON public.adc_correction_request USING btree (base_record_version_id)`。
- `adc_correction_request_dentist_confirmed_by_id_4783661f`：`CREATE INDEX adc_correction_request_dentist_confirmed_by_id_4783661f ON public.adc_correction_request USING btree (dentist_confirmed_by_id)`。
- `adc_correction_request_pkey`：`CREATE UNIQUE INDEX adc_correction_request_pkey ON public.adc_correction_request USING btree (id)`。
- `adc_correction_request_requester_id_4e899b38`：`CREATE INDEX adc_correction_request_requester_id_4e899b38 ON public.adc_correction_request USING btree (requester_id)`。
- `adc_correction_request_reviewer_id_6ab618bf`：`CREATE INDEX adc_correction_request_reviewer_id_6ab618bf ON public.adc_correction_request USING btree (reviewer_id)`。
- `adc_correction_request_visit_id_8b8fcf3e`：`CREATE INDEX adc_correction_request_visit_id_8b8fcf3e ON public.adc_correction_request USING btree (visit_id)`。
- `one_open_correction_per_visit`：`CREATE UNIQUE INDEX one_open_correction_per_visit ON public.adc_correction_request USING btree (visit_id) WHERE ((status)::text = 'OPEN'::text)`。

跨表及历史触发器：

- `correction_history_guard`：`CREATE TRIGGER correction_history_guard BEFORE DELETE OR UPDATE ON public.adc_correction_request FOR EACH ROW EXECUTE FUNCTION adc_protect_closed_correction()`。

## adc_cost_allocation

模型：`finance.CostAllocation`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| report_id | bigint | FK | 否 | `adc_management_report.id` |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |
| shift_minutes | integer | — | 否 | — |
| direct_cost | numeric(16,2) | — | 否 | — |
| shared_cost | numeric(16,2) | — | 否 | — |
| production | numeric(16,2) | — | 否 | — |
| contribution | numeric(16,2) | — | 否 | — |
| basis | jsonb | — | 否 | — |

数据库约束：

- `adc_cost_allocation_dentist_id_932816a7_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cost_allocation_pkey`：`PRIMARY KEY (id)`。
- `adc_cost_allocation_report_id_24e605be_fk_adc_manag`：`FOREIGN KEY (report_id) REFERENCES adc_management_report(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cost_allocation_shift_minutes_check`：`CHECK ((shift_minutes >= 0))`。
- `report_dentist_allocation_unique`：`UNIQUE (report_id, dentist_id)`。

索引（含条件唯一索引）：

- `adc_cost_allocation_dentist_id_932816a7`：`CREATE INDEX adc_cost_allocation_dentist_id_932816a7 ON public.adc_cost_allocation USING btree (dentist_id)`。
- `adc_cost_allocation_pkey`：`CREATE UNIQUE INDEX adc_cost_allocation_pkey ON public.adc_cost_allocation USING btree (id)`。
- `adc_cost_allocation_report_id_24e605be`：`CREATE INDEX adc_cost_allocation_report_id_24e605be ON public.adc_cost_allocation USING btree (report_id)`。
- `report_dentist_allocation_unique`：`CREATE UNIQUE INDEX report_dentist_allocation_unique ON public.adc_cost_allocation USING btree (report_id, dentist_id)`。

跨表及历史触发器：

- `cost_allocation_history`：`CREATE TRIGGER cost_allocation_history BEFORE DELETE OR UPDATE ON public.adc_cost_allocation FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_cost_month

模型：`finance.CostMonth`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 是 | `adc_clinic.id` |
| year | smallint | — | 否 | — |
| month | smallint | — | 否 | — |
| revision | integer | — | 否 | — |
| coverage | jsonb | — | 否 | — |

数据库约束：

- `adc_cost_month_clinic_id_cba48857_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_cost_month_month_check`：`CHECK ((month >= 0))`。
- `adc_cost_month_pkey`：`PRIMARY KEY (id)`。
- `adc_cost_month_revision_check`：`CHECK ((revision >= 0))`。
- `adc_cost_month_year_check`：`CHECK ((year >= 0))`。
- `cost_month_range`：`CHECK (((month >= 1) AND (month <= 12) AND (year >= 1900) AND (year <= 9998)))`。

索引（含条件唯一索引）：

- `adc_cost_month_clinic_id_cba48857`：`CREATE INDEX adc_cost_month_clinic_id_cba48857 ON public.adc_cost_month USING btree (clinic_id)`。
- `adc_cost_month_pkey`：`CREATE UNIQUE INDEX adc_cost_month_pkey ON public.adc_cost_month USING btree (id)`。
- `clinic_cost_month_unique`：`CREATE UNIQUE INDEX clinic_cost_month_unique ON public.adc_cost_month USING btree (clinic_id, year, month) WHERE (clinic_id IS NOT NULL)`。
- `hq_cost_month_unique`：`CREATE UNIQUE INDEX hq_cost_month_unique ON public.adc_cost_month USING btree (year, month) WHERE (clinic_id IS NULL)`。

跨表及历史触发器：


## adc_daily_close

模型：`finance.DailyClose`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| operation_id | uuid | UK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| business_date | date | — | 否 | — |
| version | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_daily_close.id` |
| snapshot | jsonb | — | 否 | — |
| declared | jsonb | — | 否 | — |
| evidence | character varying(500) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| state | character varying(10) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| review_operation_id | character varying(64) | — | 是 | — |

数据库约束：

- `adc_daily_close_clinic_id_e236946f_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_daily_close_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_daily_close_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_daily_close_pkey`：`PRIMARY KEY (id)`。
- `adc_daily_close_prepared_by_id_9f033988_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_daily_close_previous_id_8167a489_fk_adc_daily_close_id`：`FOREIGN KEY (previous_id) REFERENCES adc_daily_close(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_daily_close_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_daily_close_reviewed_by_id_65105bf9_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_daily_close_version_check`：`CHECK ((version >= 0))`。
- `daily_independent_review`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `daily_positive_version`：`CHECK ((version >= 1))`。
- `daily_review_metadata`：`CHECK ((((lock_version = 0) AND ((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((lock_version = 1) AND (reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['APPROVED'::character varying, 'REJECTED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。
- `daily_version_unique`：`UNIQUE (clinic_id, business_date, version)`。

索引（含条件唯一索引）：

- `adc_daily_close_clinic_id_e236946f`：`CREATE INDEX adc_daily_close_clinic_id_e236946f ON public.adc_daily_close USING btree (clinic_id)`。
- `adc_daily_close_operation_id_key`：`CREATE UNIQUE INDEX adc_daily_close_operation_id_key ON public.adc_daily_close USING btree (operation_id)`。
- `adc_daily_close_pkey`：`CREATE UNIQUE INDEX adc_daily_close_pkey ON public.adc_daily_close USING btree (id)`。
- `adc_daily_close_prepared_by_id_9f033988`：`CREATE INDEX adc_daily_close_prepared_by_id_9f033988 ON public.adc_daily_close USING btree (prepared_by_id)`。
- `adc_daily_close_previous_id_key`：`CREATE UNIQUE INDEX adc_daily_close_previous_id_key ON public.adc_daily_close USING btree (previous_id)`。
- `adc_daily_close_reviewed_by_id_65105bf9`：`CREATE INDEX adc_daily_close_reviewed_by_id_65105bf9 ON public.adc_daily_close USING btree (reviewed_by_id)`。
- `daily_one_pending`：`CREATE UNIQUE INDEX daily_one_pending ON public.adc_daily_close USING btree (clinic_id, business_date) WHERE ((state)::text = 'PENDING'::text)`。
- `daily_queue_idx`：`CREATE INDEX daily_queue_idx ON public.adc_daily_close USING btree (state, business_date)`。
- `daily_review_operation_unique`：`CREATE UNIQUE INDEX daily_review_operation_unique ON public.adc_daily_close USING btree (review_operation_id) WHERE ((review_operation_id IS NOT NULL) AND (NOT ((review_operation_id)::text = ''::text)))`。
- `daily_version_unique`：`CREATE UNIQUE INDEX daily_version_unique ON public.adc_daily_close USING btree (clinic_id, business_date, version)`。

跨表及历史触发器：

- `daily_close_history`：`CREATE TRIGGER daily_close_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_daily_close FOR EACH ROW EXECUTE FUNCTION adc_daily_close_guard()`。

## adc_dentist

模型：`registry.Dentist`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| employee_no | character varying(24) | UK | 否 | — |
| name | character varying(80) | — | 否 | — |
| date_of_birth | date | — | 否 | — |
| home_address | character varying(255) | — | 否 | — |
| phone | character varying(32) | — | 否 | — |
| email | character varying(254) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_dentist_employee_no_key`：`UNIQUE (employee_no)`。
- `adc_dentist_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_dentist_employee_no_16716599_like`：`CREATE INDEX adc_dentist_employee_no_16716599_like ON public.adc_dentist USING btree (employee_no varchar_pattern_ops)`。
- `adc_dentist_employee_no_key`：`CREATE UNIQUE INDEX adc_dentist_employee_no_key ON public.adc_dentist USING btree (employee_no)`。
- `adc_dentist_pkey`：`CREATE UNIQUE INDEX adc_dentist_pkey ON public.adc_dentist USING btree (id)`。

跨表及历史触发器：


## adc_dentist_clinic_affiliation

模型：`registry.DentistClinicAffiliation`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| kind | character varying(12) | — | 否 | — |
| starts_on | date | — | 否 | — |
| ends_on | date | — | 是 | — |
| state | character varying(8) | — | 否 | — |
| revision | integer | — | 否 | — |
| published_version_id | bigint | FK | 是 | `adc_profile_version.id` |
| listing_published | boolean | — | 否 | — |

数据库约束：

- `adc_dentist_clinic_a_clinic_id_683ad1d3_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_clinic_a_dentist_id_710bad25_fk_adc_denti`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_clinic_a_published_version_id_2caf4920_fk_adc_profi`：`FOREIGN KEY (published_version_id) REFERENCES adc_profile_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_clinic_affiliation_pkey`：`PRIMARY KEY (id)`。
- `adc_dentist_clinic_affiliation_revision_check`：`CHECK ((revision >= 0))`。
- `affiliation_date_order`：`CHECK (((ends_on IS NULL) OR (ends_on >= starts_on)))`。
- `affiliation_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['ACTIVE'::character varying, 'ENDED'::character varying])::text[])))`。
- `dentist_clinic_affiliation_unique`：`UNIQUE (dentist_id, clinic_id)`。

索引（含条件唯一索引）：

- `adc_dentist_clinic_affiliation_clinic_id_683ad1d3`：`CREATE INDEX adc_dentist_clinic_affiliation_clinic_id_683ad1d3 ON public.adc_dentist_clinic_affiliation USING btree (clinic_id)`。
- `adc_dentist_clinic_affiliation_dentist_id_710bad25`：`CREATE INDEX adc_dentist_clinic_affiliation_dentist_id_710bad25 ON public.adc_dentist_clinic_affiliation USING btree (dentist_id)`。
- `adc_dentist_clinic_affiliation_pkey`：`CREATE UNIQUE INDEX adc_dentist_clinic_affiliation_pkey ON public.adc_dentist_clinic_affiliation USING btree (id)`。
- `adc_dentist_clinic_affiliation_published_version_id_2caf4920`：`CREATE INDEX adc_dentist_clinic_affiliation_published_version_id_2caf4920 ON public.adc_dentist_clinic_affiliation USING btree (published_version_id)`。
- `dentist_clinic_affiliation_unique`：`CREATE UNIQUE INDEX dentist_clinic_affiliation_unique ON public.adc_dentist_clinic_affiliation USING btree (dentist_id, clinic_id)`。

跨表及历史触发器：


## adc_dentist_qualification

模型：`registry.DentistQualification`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |
| qualification_id | bigint | FK | 否 | `adc_qualification.id` |
| notes | text | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_dentist_qualific_qualification_id_805becd7_fk_adc_quali`：`FOREIGN KEY (qualification_id) REFERENCES adc_qualification(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_qualification_dentist_id_dd3b620d_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_qualification_pkey`：`PRIMARY KEY (id)`。
- `dentist_qualification_unique`：`UNIQUE (dentist_id, qualification_id)`。

索引（含条件唯一索引）：

- `adc_dentist_qualification_dentist_id_dd3b620d`：`CREATE INDEX adc_dentist_qualification_dentist_id_dd3b620d ON public.adc_dentist_qualification USING btree (dentist_id)`。
- `adc_dentist_qualification_pkey`：`CREATE UNIQUE INDEX adc_dentist_qualification_pkey ON public.adc_dentist_qualification USING btree (id)`。
- `adc_dentist_qualification_qualification_id_805becd7`：`CREATE INDEX adc_dentist_qualification_qualification_id_805becd7 ON public.adc_dentist_qualification USING btree (qualification_id)`。
- `dentist_qualification_unique`：`CREATE UNIQUE INDEX dentist_qualification_unique ON public.adc_dentist_qualification USING btree (dentist_id, qualification_id)`。

跨表及历史触发器：


## adc_dentist_quarter_cost

模型：`finance.DentistQuarterCost`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| quarter_id | bigint | FK | 否 | `adc_quarter.id` |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |
| cost_status | character varying(12) | — | 否 | — |
| supply_cost | numeric(16,2) | — | 是 | — |
| operating_expense | numeric(16,2) | — | 是 | — |
| confirmed_by_id | bigint | FK | 是 | `adc_user.id` |
| confirmed_at | timestamp with time zone | — | 是 | — |
| notes | text | — | 否 | — |

数据库约束：

- `adc_dentist_quarter__confirmed_by_id_ccef4ccd_fk_adc_user_`：`FOREIGN KEY (confirmed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_quarter_cost_dentist_id_88932853_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dentist_quarter_cost_pkey`：`PRIMARY KEY (id)`。
- `adc_dentist_quarter_cost_quarter_id_e640de6c_fk_adc_quarter_id`：`FOREIGN KEY (quarter_id) REFERENCES adc_quarter(id) DEFERRABLE INITIALLY DEFERRED`。
- `cost_confirmation_valid`：`CHECK ((((confirmed_at IS NOT NULL) AND (confirmed_by_id IS NOT NULL) AND ((cost_status)::text = 'CONFIRMED'::text) AND (operating_expense IS NOT NULL) AND (supply_cost IS NOT NULL)) OR ((NOT ((cost_status)::text = 'CONFIRMED'::text)) AND (confirmed_at IS NULL) AND (confirmed_by_id IS NULL))))`。
- `cost_nonnegative`：`CHECK ((((supply_cost IS NULL) OR (supply_cost >= (0)::numeric)) AND ((operating_expense IS NULL) OR (operating_expense >= (0)::numeric))))`。
- `cost_status_valid`：`CHECK (((cost_status)::text = ANY ((ARRAY['MISSING'::character varying, 'DRAFT'::character varying, 'CONFIRMED'::character varying])::text[])))`。
- `dentist_quarter_unique`：`UNIQUE (quarter_id, dentist_id)`。
- `missing_cost_is_null`：`CHECK (((NOT ((cost_status)::text = 'MISSING'::text)) OR ((operating_expense IS NULL) AND (supply_cost IS NULL))))`。

索引（含条件唯一索引）：

- `adc_dentist_quarter_cost_confirmed_by_id_ccef4ccd`：`CREATE INDEX adc_dentist_quarter_cost_confirmed_by_id_ccef4ccd ON public.adc_dentist_quarter_cost USING btree (confirmed_by_id)`。
- `adc_dentist_quarter_cost_dentist_id_88932853`：`CREATE INDEX adc_dentist_quarter_cost_dentist_id_88932853 ON public.adc_dentist_quarter_cost USING btree (dentist_id)`。
- `adc_dentist_quarter_cost_pkey`：`CREATE UNIQUE INDEX adc_dentist_quarter_cost_pkey ON public.adc_dentist_quarter_cost USING btree (id)`。
- `adc_dentist_quarter_cost_quarter_id_e640de6c`：`CREATE INDEX adc_dentist_quarter_cost_quarter_id_e640de6c ON public.adc_dentist_quarter_cost USING btree (quarter_id)`。
- `dentist_quarter_unique`：`CREATE UNIQUE INDEX dentist_quarter_unique ON public.adc_dentist_quarter_cost USING btree (quarter_id, dentist_id)`。

跨表及历史触发器：


## adc_department

模型：`scheduling.Department`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| code | character varying(40) | — | 否 | — |
| name | character varying(100) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_department_clinic_id_3dacec5d_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_department_pkey`：`PRIMARY KEY (id)`。
- `department_clinic_code`：`UNIQUE (clinic_id, code)`。

索引（含条件唯一索引）：

- `adc_department_clinic_id_3dacec5d`：`CREATE INDEX adc_department_clinic_id_3dacec5d ON public.adc_department USING btree (clinic_id)`。
- `adc_department_pkey`：`CREATE UNIQUE INDEX adc_department_pkey ON public.adc_department USING btree (id)`。
- `department_clinic_code`：`CREATE UNIQUE INDEX department_clinic_code ON public.adc_department USING btree (clinic_id, code)`。

跨表及历史触发器：


## adc_department_hours

模型：`scheduling.DepartmentHours`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| department_id | bigint | FK | 否 | `adc_department.id` |
| weekday | smallint | — | 否 | — |
| opens_at | time without time zone | — | 否 | — |
| closes_at | time without time zone | — | 否 | — |

数据库约束：

- `adc_department_hours_department_id_661a9154_fk_adc_depar`：`FOREIGN KEY (department_id) REFERENCES adc_department(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_department_hours_pkey`：`PRIMARY KEY (id)`。
- `adc_department_hours_weekday_check`：`CHECK ((weekday >= 0))`。
- `department_hours_valid`：`CHECK (((closes_at > opens_at) AND (weekday <= 6)))`。

索引（含条件唯一索引）：

- `adc_department_hours_department_id_661a9154`：`CREATE INDEX adc_department_hours_department_id_661a9154 ON public.adc_department_hours USING btree (department_id)`。
- `adc_department_hours_pkey`：`CREATE UNIQUE INDEX adc_department_hours_pkey ON public.adc_department_hours USING btree (id)`。

跨表及历史触发器：


## adc_dispense_movement

模型：`clinical.DispenseMovement`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| line_id | bigint | FK | 否 | `adc_pharmacy_quote_line.id` |
| kind | character varying(6) | — | 否 | — |
| original_issue_id | bigint | FK | 是 | `adc_dispense_movement.id` |
| quantity | integer | — | 否 | — |
| requires_batch | boolean | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_prescription_duty.id` |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| occurred_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_dispense_movemen_duty_id_b8137e17_fk_adc_presc`：`FOREIGN KEY (duty_id) REFERENCES adc_prescription_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dispense_movemen_line_id_821ea801_fk_adc_pharm`：`FOREIGN KEY (line_id) REFERENCES adc_pharmacy_quote_line(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dispense_movemen_original_issue_id_f02eec27_fk_adc_dispe`：`FOREIGN KEY (original_issue_id) REFERENCES adc_dispense_movement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dispense_movement_actor_id_da903136_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_dispense_movement_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_dispense_movement_pkey`：`PRIMARY KEY (id)`。
- `adc_dispense_movement_quantity_check`：`CHECK ((quantity >= 0))`。
- `dispense_movement_values`：`CHECK (((quantity >= 1) AND (quantity <= 9999) AND (NOT ((reason)::text = ''::text)) AND ((((kind)::text = 'ISSUE'::text) AND (original_issue_id IS NULL)) OR (((kind)::text = 'RETURN'::text) AND (original_issue_id IS NOT NULL)))))`。
- `dispense_stock_required`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_dispense_movement_actor_id_da903136`：`CREATE INDEX adc_dispense_movement_actor_id_da903136 ON public.adc_dispense_movement USING btree (actor_id)`。
- `adc_dispense_movement_duty_id_b8137e17`：`CREATE INDEX adc_dispense_movement_duty_id_b8137e17 ON public.adc_dispense_movement USING btree (duty_id)`。
- `adc_dispense_movement_line_id_821ea801`：`CREATE INDEX adc_dispense_movement_line_id_821ea801 ON public.adc_dispense_movement USING btree (line_id)`。
- `adc_dispense_movement_operation_id_key`：`CREATE UNIQUE INDEX adc_dispense_movement_operation_id_key ON public.adc_dispense_movement USING btree (operation_id)`。
- `adc_dispense_movement_original_issue_id_f02eec27`：`CREATE INDEX adc_dispense_movement_original_issue_id_f02eec27 ON public.adc_dispense_movement USING btree (original_issue_id)`。
- `adc_dispense_movement_pkey`：`CREATE UNIQUE INDEX adc_dispense_movement_pkey ON public.adc_dispense_movement USING btree (id)`。

跨表及历史触发器：

- `dispense_retained`：`CREATE TRIGGER dispense_retained BEFORE DELETE OR UPDATE ON public.adc_dispense_movement FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `dispense_scope`：`CREATE TRIGGER dispense_scope BEFORE INSERT ON public.adc_dispense_movement FOR EACH ROW EXECUTE FUNCTION adc_guard_dispense_movement()`。
- `dispense_stock_required`：`CREATE CONSTRAINT TRIGGER dispense_stock_required AFTER INSERT ON public.adc_dispense_movement DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_stock_links()`。
- `dispense_use_consistency`：`CREATE TRIGGER dispense_use_consistency BEFORE INSERT ON public.adc_dispense_movement FOR EACH ROW EXECUTE FUNCTION adc_guard_administered_return()`。

## adc_equipment_asset

模型：`equipment.EquipmentAsset`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| asset_code | character varying(40) | — | 否 | — |
| name | character varying(120) | — | 否 | — |
| category | character varying(16) | — | 否 | — |
| location | character varying(120) | — | 否 | — |
| acquired_on | date | — | 否 | — |
| acquisition_cost | numeric(16,2) | — | 是 | — |
| next_service_due | date | — | 是 | — |
| state | character varying(16) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| registered_by_id | bigint | FK | 否 | `adc_user.id` |
| registered_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_equipment_asset_clinic_id_b7a09438_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_asset_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_equipment_asset_pkey`：`PRIMARY KEY (id)`。
- `adc_equipment_asset_registered_by_id_94b16682_fk_adc_user_id`：`FOREIGN KEY (registered_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `equipment_category_valid`：`CHECK (((category)::text = ANY ((ARRAY['CHAIR'::character varying, 'IMAGING'::character varying, 'STERILIZER'::character varying, 'OTHER'::character varying])::text[])))`。
- `equipment_code_unique`：`UNIQUE (asset_code)`。
- `equipment_cost_nonnegative`：`CHECK (((acquisition_cost IS NULL) OR (acquisition_cost >= (0)::numeric)))`。
- `equipment_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `equipment_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['IN_SERVICE'::character varying, 'MAINTENANCE'::character varying, 'RETIRED'::character varying])::text[])))`。
- `maintenance_asset_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_equipment_asset_clinic_id_b7a09438`：`CREATE INDEX adc_equipment_asset_clinic_id_b7a09438 ON public.adc_equipment_asset USING btree (clinic_id)`。
- `adc_equipment_asset_pkey`：`CREATE UNIQUE INDEX adc_equipment_asset_pkey ON public.adc_equipment_asset USING btree (id)`。
- `adc_equipment_asset_registered_by_id_94b16682`：`CREATE INDEX adc_equipment_asset_registered_by_id_94b16682 ON public.adc_equipment_asset USING btree (registered_by_id)`。
- `equipment_code_unique`：`CREATE UNIQUE INDEX equipment_code_unique ON public.adc_equipment_asset USING btree (asset_code)`。

跨表及历史触发器：

- `equipment_asset_history`：`CREATE TRIGGER equipment_asset_history BEFORE DELETE OR UPDATE ON public.adc_equipment_asset FOR EACH ROW EXECUTE FUNCTION adc_equipment_asset_guard()`。
- `equipment_final_consistency`：`CREATE CONSTRAINT TRIGGER equipment_final_consistency AFTER INSERT OR UPDATE ON public.adc_equipment_asset DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_equipment_final_guard()`。
- `maintenance_asset_consistency`：`CREATE CONSTRAINT TRIGGER maintenance_asset_consistency AFTER INSERT OR UPDATE ON public.adc_equipment_asset DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_maintenance_final_guard()`。

## adc_equipment_cost_amendment

模型：`equipment.EquipmentCostAmendment`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| event_id | bigint | FK | 否 | `adc_equipment_event.id` |
| operation_id | uuid | UK | 否 | — |
| based_amendment_id | bigint | FK | 是 | `adc_equipment_cost_amendment.id` |
| previous_cost | numeric(16,2) | — | 是 | — |
| proposed_cost | numeric(16,2) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_equipment_cost_a_based_amendment_id_1058b1a6_fk_adc_equip`：`FOREIGN KEY (based_amendment_id) REFERENCES adc_equipment_cost_amendment(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_cost_a_event_id_ae5c468c_fk_adc_equip`：`FOREIGN KEY (event_id) REFERENCES adc_equipment_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_cost_a_prepared_by_id_ad609aa8_fk_adc_user_`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_cost_a_reviewed_by_id_a0069238_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_cost_amendment_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_equipment_cost_amendment_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_equipment_cost_amendment_pkey`：`PRIMARY KEY (id)`。
- `equip_cost_no_self_review`：`CHECK ((NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL))))`。
- `equip_cost_nonnegative`：`CHECK ((proposed_cost >= (0)::numeric))`。
- `equip_cost_review_metadata`：`CHECK ((((lock_version = 0) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((lock_version = 1) AND (reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['APPROVED'::character varying, 'REJECTED'::character varying])::text[])))))`。
- `equip_cost_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_equipment_cost_amendment_based_amendment_id_1058b1a6`：`CREATE INDEX adc_equipment_cost_amendment_based_amendment_id_1058b1a6 ON public.adc_equipment_cost_amendment USING btree (based_amendment_id)`。
- `adc_equipment_cost_amendment_event_id_ae5c468c`：`CREATE INDEX adc_equipment_cost_amendment_event_id_ae5c468c ON public.adc_equipment_cost_amendment USING btree (event_id)`。
- `adc_equipment_cost_amendment_operation_id_key`：`CREATE UNIQUE INDEX adc_equipment_cost_amendment_operation_id_key ON public.adc_equipment_cost_amendment USING btree (operation_id)`。
- `adc_equipment_cost_amendment_pkey`：`CREATE UNIQUE INDEX adc_equipment_cost_amendment_pkey ON public.adc_equipment_cost_amendment USING btree (id)`。
- `adc_equipment_cost_amendment_prepared_by_id_ad609aa8`：`CREATE INDEX adc_equipment_cost_amendment_prepared_by_id_ad609aa8 ON public.adc_equipment_cost_amendment USING btree (prepared_by_id)`。
- `adc_equipment_cost_amendment_reviewed_by_id_a0069238`：`CREATE INDEX adc_equipment_cost_amendment_reviewed_by_id_a0069238 ON public.adc_equipment_cost_amendment USING btree (reviewed_by_id)`。
- `equip_cost_event_state_idx`：`CREATE INDEX equip_cost_event_state_idx ON public.adc_equipment_cost_amendment USING btree (event_id, state, id)`。
- `equip_cost_one_pending`：`CREATE UNIQUE INDEX equip_cost_one_pending ON public.adc_equipment_cost_amendment USING btree (event_id) WHERE ((state)::text = 'PENDING'::text)`。

跨表及历史触发器：

- `equipment_cost_history`：`CREATE TRIGGER equipment_cost_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_equipment_cost_amendment FOR EACH ROW EXECUTE FUNCTION adc_equipment_cost_guard()`。

## adc_equipment_event

模型：`equipment.EquipmentEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| asset_id | bigint | FK | 否 | `adc_equipment_asset.id` |
| operation_id | uuid | UK | 否 | — |
| sequence | integer | — | 否 | — |
| kind | character varying(16) | — | 否 | — |
| previous_state | character varying(16) | — | 否 | — |
| next_state | character varying(16) | — | 否 | — |
| performed_on | date | — | 否 | — |
| next_service_due | date | — | 是 | — |
| cost | numeric(16,2) | — | 是 | — |
| note | character varying(500) | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_equipment_event_asset_id_ecd6bb05_fk_adc_equipment_asset_id`：`FOREIGN KEY (asset_id) REFERENCES adc_equipment_asset(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_equipment_event_pkey`：`PRIMARY KEY (id)`。
- `adc_equipment_event_recorded_by_id_4c2c7ad0_fk_adc_user_id`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_equipment_event_sequence_check`：`CHECK ((sequence >= 0))`。
- `equipment_event_cost_nonnegative`：`CHECK (((cost IS NULL) OR (cost >= (0)::numeric)))`。
- `equipment_event_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['REGISTER'::character varying, 'MAINTENANCE'::character varying, 'SERVICE'::character varying, 'RETIRE'::character varying])::text[])))`。
- `equipment_event_sequence_unique`：`UNIQUE (asset_id, sequence)`。
- `equipment_event_state_valid`：`CHECK (((next_state)::text = ANY ((ARRAY['IN_SERVICE'::character varying, 'MAINTENANCE'::character varying, 'RETIRED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_equipment_event_asset_id_ecd6bb05`：`CREATE INDEX adc_equipment_event_asset_id_ecd6bb05 ON public.adc_equipment_event USING btree (asset_id)`。
- `adc_equipment_event_operation_id_key`：`CREATE UNIQUE INDEX adc_equipment_event_operation_id_key ON public.adc_equipment_event USING btree (operation_id)`。
- `adc_equipment_event_pkey`：`CREATE UNIQUE INDEX adc_equipment_event_pkey ON public.adc_equipment_event USING btree (id)`。
- `adc_equipment_event_recorded_by_id_4c2c7ad0`：`CREATE INDEX adc_equipment_event_recorded_by_id_4c2c7ad0 ON public.adc_equipment_event USING btree (recorded_by_id)`。
- `equipment_event_sequence_unique`：`CREATE UNIQUE INDEX equipment_event_sequence_unique ON public.adc_equipment_event USING btree (asset_id, sequence)`。

跨表及历史触发器：

- `equipment_event_history`：`CREATE TRIGGER equipment_event_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_equipment_event FOR EACH ROW EXECUTE FUNCTION adc_equipment_event_guard()`。

## adc_examination_duty

模型：`clinical.ExaminationDuty`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| project_id | bigint | FK | 否 | `adc_examination_project.id` |
| user_id | bigint | FK | 否 | `adc_user.id` |
| kind | character varying(12) | — | 否 | — |
| is_active | boolean | — | 否 | — |
| valid_from | timestamp with time zone | — | 是 | — |
| valid_until | timestamp with time zone | — | 是 | — |
| reference | character varying(120) | — | 否 | — |

数据库约束：

- `adc_examination_duty_pkey`：`PRIMARY KEY (id)`。
- `adc_examination_duty_project_id_f2d65bf4_fk_adc_exami`：`FOREIGN KEY (project_id) REFERENCES adc_examination_project(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_duty_user_id_054c984f_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `examination_duty_term_valid`：`CHECK ((((valid_from IS NULL) AND (valid_until IS NULL)) OR ((valid_from IS NOT NULL) AND (valid_until > valid_from) AND (valid_until IS NOT NULL))))`。
- `examination_duty_unique`：`UNIQUE (project_id, user_id, kind)`。

索引（含条件唯一索引）：

- `adc_examination_duty_pkey`：`CREATE UNIQUE INDEX adc_examination_duty_pkey ON public.adc_examination_duty USING btree (id)`。
- `adc_examination_duty_project_id_f2d65bf4`：`CREATE INDEX adc_examination_duty_project_id_f2d65bf4 ON public.adc_examination_duty USING btree (project_id)`。
- `adc_examination_duty_user_id_054c984f`：`CREATE INDEX adc_examination_duty_user_id_054c984f ON public.adc_examination_duty USING btree (user_id)`。
- `examination_duty_unique`：`CREATE UNIQUE INDEX examination_duty_unique ON public.adc_examination_duty USING btree (project_id, user_id, kind)`。

跨表及历史触发器：


## adc_examination_event

模型：`clinical.ExaminationEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| order_id | bigint | FK | 否 | `adc_examination_order.id` |
| report_id | bigint | FK | 是 | `adc_examination_report.id` |
| action | character varying(12) | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| occurred_at | timestamp with time zone | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |

数据库约束：

- `adc_examination_even_order_id_442b5efd_fk_adc_exami`：`FOREIGN KEY (order_id) REFERENCES adc_examination_order(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_even_report_id_b7764eaf_fk_adc_exami`：`FOREIGN KEY (report_id) REFERENCES adc_examination_report(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_event_actor_id_20f70b22_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_examination_event_pkey`：`PRIMARY KEY (id)`。
- `examination_event_report`：`CHECK (((((action)::text = ANY ((ARRAY['ORDER'::character varying, 'EXECUTE'::character varying])::text[])) AND (report_id IS NULL)) OR (((action)::text = ANY ((ARRAY['SUBMIT'::character varying, 'APPROVE'::character varying, 'RETURN'::character varying, 'PUBLISH'::character varying, 'WITHDRAW'::character varying])::text[])) AND (report_id IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_examination_event_actor_id_20f70b22`：`CREATE INDEX adc_examination_event_actor_id_20f70b22 ON public.adc_examination_event USING btree (actor_id)`。
- `adc_examination_event_operation_id_key`：`CREATE UNIQUE INDEX adc_examination_event_operation_id_key ON public.adc_examination_event USING btree (operation_id)`。
- `adc_examination_event_order_id_442b5efd`：`CREATE INDEX adc_examination_event_order_id_442b5efd ON public.adc_examination_event USING btree (order_id)`。
- `adc_examination_event_pkey`：`CREATE UNIQUE INDEX adc_examination_event_pkey ON public.adc_examination_event USING btree (id)`。
- `adc_examination_event_report_id_b7764eaf`：`CREATE INDEX adc_examination_event_report_id_b7764eaf ON public.adc_examination_event USING btree (report_id)`。
- `examination_independent_decision`：`CREATE UNIQUE INDEX examination_independent_decision ON public.adc_examination_event USING btree (report_id) WHERE ((action)::text = ANY ((ARRAY['APPROVE'::character varying, 'RETURN'::character varying])::text[]))`。
- `examination_report_event_unique`：`CREATE UNIQUE INDEX examination_report_event_unique ON public.adc_examination_event USING btree (report_id, action) WHERE (report_id IS NOT NULL)`。

跨表及历史触发器：

- `adc_examination_event_retained`：`CREATE TRIGGER adc_examination_event_retained BEFORE DELETE OR UPDATE ON public.adc_examination_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_examination_followup

模型：`clinical.ExaminationFollowup`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| release_id | bigint | FK | 否 | `adc_examination_event.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| kind | character varying(8) | — | 否 | — |
| instruction_id | bigint | FK | 是 | `adc_next_visit_instruction.id` |
| due_at | timestamp with time zone | — | 是 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_examination_foll_instruction_id_19e94b41_fk_adc_next_`：`FOREIGN KEY (instruction_id) REFERENCES adc_next_visit_instruction(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_foll_release_id_878942b1_fk_adc_exami`：`FOREIGN KEY (release_id) REFERENCES adc_examination_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_followup_actor_id_3a7efc78_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_followup_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_examination_followup_pkey`：`PRIMARY KEY (id)`。
- `examination_followup_kind_fields`：`CHECK ((((due_at IS NULL) AND (instruction_id IS NULL) AND ((kind)::text = 'NONE'::text)) OR ((due_at IS NULL) AND (instruction_id IS NOT NULL) AND ((kind)::text = 'BOOK'::text)) OR ((due_at IS NOT NULL) AND (instruction_id IS NULL) AND ((kind)::text = 'CONTACT'::text))))`。

索引（含条件唯一索引）：

- `adc_examination_followup_actor_id_3a7efc78`：`CREATE INDEX adc_examination_followup_actor_id_3a7efc78 ON public.adc_examination_followup USING btree (actor_id)`。
- `adc_examination_followup_instruction_id_19e94b41`：`CREATE INDEX adc_examination_followup_instruction_id_19e94b41 ON public.adc_examination_followup USING btree (instruction_id)`。
- `adc_examination_followup_operation_id_key`：`CREATE UNIQUE INDEX adc_examination_followup_operation_id_key ON public.adc_examination_followup USING btree (operation_id)`。
- `adc_examination_followup_pkey`：`CREATE UNIQUE INDEX adc_examination_followup_pkey ON public.adc_examination_followup USING btree (id)`。
- `adc_examination_followup_release_id_878942b1`：`CREATE INDEX adc_examination_followup_release_id_878942b1 ON public.adc_examination_followup USING btree (release_id)`。

跨表及历史触发器：

- `adc_examination_followup_retained`：`CREATE TRIGGER adc_examination_followup_retained BEFORE DELETE OR UPDATE ON public.adc_examination_followup FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_examination_notice

模型：`clinical.ExaminationNotice`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| event_id | bigint | UK / FK | 否 | `adc_examination_event.id` |
| kind | character varying(10) | — | 否 | — |
| read_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_examination_noti_event_id_7d12e2a4_fk_adc_exami`：`FOREIGN KEY (event_id) REFERENCES adc_examination_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_notice_event_id_key`：`UNIQUE (event_id)`。
- `adc_examination_notice_pkey`：`PRIMARY KEY (id)`。
- `examination_notice_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['RELEASED'::character varying, 'CORRECTED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_examination_notice_event_id_key`：`CREATE UNIQUE INDEX adc_examination_notice_event_id_key ON public.adc_examination_notice USING btree (event_id)`。
- `adc_examination_notice_pkey`：`CREATE UNIQUE INDEX adc_examination_notice_pkey ON public.adc_examination_notice USING btree (id)`。

跨表及历史触发器：


## adc_examination_order

模型：`clinical.ExaminationOrder`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| project_id | bigint | FK | 否 | `adc_examination_project.id` |
| project_name | character varying(100) | — | 否 | — |
| number | character varying(35) | UK | 否 | — |
| requested_by_id | bigint | FK | 否 | `adc_user.id` |
| requested_at | timestamp with time zone | — | 否 | — |
| purpose | character varying(500) | — | 否 | — |
| performed_at | timestamp with time zone | — | 是 | — |
| performed_by_id | bigint | FK | 是 | `adc_user.id` |
| source_reference | character varying(120) | — | 否 | — |
| active_release_id | bigint | FK | 是 | `adc_examination_event.id` |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_examination_orde_active_release_id_ddb3ce2f_fk_adc_exami`：`FOREIGN KEY (active_release_id) REFERENCES adc_examination_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_orde_project_id_3718f592_fk_adc_exami`：`FOREIGN KEY (project_id) REFERENCES adc_examination_project(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_orde_source_record_id_c8af5439_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_order_number_key`：`UNIQUE (number)`。
- `adc_examination_order_performed_by_id_7016e173_fk_adc_user_id`：`FOREIGN KEY (performed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_order_pkey`：`PRIMARY KEY (id)`。
- `adc_examination_order_requested_by_id_7aeb6b31_fk_adc_user_id`：`FOREIGN KEY (requested_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_order_revision_check`：`CHECK ((revision >= 0))`。
- `examination_execution_complete`：`CHECK ((((performed_at IS NULL) AND (performed_by_id IS NULL) AND ((source_reference)::text = ''::text)) OR ((performed_at IS NOT NULL) AND (performed_by_id IS NOT NULL) AND (NOT ((source_reference)::text = ''::text)))))`。

索引（含条件唯一索引）：

- `adc_examination_order_active_release_id_ddb3ce2f`：`CREATE INDEX adc_examination_order_active_release_id_ddb3ce2f ON public.adc_examination_order USING btree (active_release_id)`。
- `adc_examination_order_number_a2f907da_like`：`CREATE INDEX adc_examination_order_number_a2f907da_like ON public.adc_examination_order USING btree (number varchar_pattern_ops)`。
- `adc_examination_order_number_key`：`CREATE UNIQUE INDEX adc_examination_order_number_key ON public.adc_examination_order USING btree (number)`。
- `adc_examination_order_performed_by_id_7016e173`：`CREATE INDEX adc_examination_order_performed_by_id_7016e173 ON public.adc_examination_order USING btree (performed_by_id)`。
- `adc_examination_order_pkey`：`CREATE UNIQUE INDEX adc_examination_order_pkey ON public.adc_examination_order USING btree (id)`。
- `adc_examination_order_project_id_3718f592`：`CREATE INDEX adc_examination_order_project_id_3718f592 ON public.adc_examination_order USING btree (project_id)`。
- `adc_examination_order_requested_by_id_7aeb6b31`：`CREATE INDEX adc_examination_order_requested_by_id_7aeb6b31 ON public.adc_examination_order USING btree (requested_by_id)`。
- `adc_examination_order_source_record_id_c8af5439`：`CREATE INDEX adc_examination_order_source_record_id_c8af5439 ON public.adc_examination_order USING btree (source_record_id)`。

跨表及历史触发器：


## adc_examination_project

模型：`clinical.ExaminationProject`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| operating_revision | bigint | — | 否 | — |
| operating_mode | character varying(10) | — | 否 | — |
| service_id | bigint | FK | 否 | `adc_booking_service.id` |
| code | character varying(40) | — | 否 | — |
| name | character varying(100) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_examination_proj_service_id_1fce6bc8_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_project_operating_revision_check`：`CHECK ((operating_revision >= 0))`。
- `adc_examination_project_pkey`：`PRIMARY KEY (id)`。
- `examination_project_code`：`UNIQUE (service_id, code)`。
- `examination_project_mode_valid`：`CHECK (((operating_mode)::text = ANY ((ARRAY['REHEARSAL'::character varying, 'SITE'::character varying, 'SUSPENDED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_examination_project_pkey`：`CREATE UNIQUE INDEX adc_examination_project_pkey ON public.adc_examination_project USING btree (id)`。
- `adc_examination_project_service_id_1fce6bc8`：`CREATE INDEX adc_examination_project_service_id_1fce6bc8 ON public.adc_examination_project USING btree (service_id)`。
- `examination_project_code`：`CREATE UNIQUE INDEX examination_project_code ON public.adc_examination_project USING btree (service_id, code)`。

跨表及历史触发器：


## adc_examination_report

模型：`clinical.ExaminationReport`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| order_id | bigint | FK | 否 | `adc_examination_order.id` |
| number | integer | — | 否 | — |
| body | character varying(2000) | — | 否 | — |
| correction_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_examination_repo_order_id_2b1ccdda_fk_adc_exami`：`FOREIGN KEY (order_id) REFERENCES adc_examination_order(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_examination_report_number_check`：`CHECK ((number >= 0))`。
- `adc_examination_report_pkey`：`PRIMARY KEY (id)`。
- `examination_correction_explained`：`CHECK (((((correction_reason)::text = ''::text) AND (number = 1)) OR ((number > 1) AND (NOT ((correction_reason)::text = ''::text)))))`。
- `examination_report_version`：`UNIQUE (order_id, number)`。

索引（含条件唯一索引）：

- `adc_examination_report_order_id_2b1ccdda`：`CREATE INDEX adc_examination_report_order_id_2b1ccdda ON public.adc_examination_report USING btree (order_id)`。
- `adc_examination_report_pkey`：`CREATE UNIQUE INDEX adc_examination_report_pkey ON public.adc_examination_report USING btree (id)`。
- `examination_report_version`：`CREATE UNIQUE INDEX examination_report_version ON public.adc_examination_report USING btree (order_id, number)`。

跨表及历史触发器：

- `adc_examination_report_retained`：`CREATE TRIGGER adc_examination_report_retained BEFORE DELETE OR UPDATE ON public.adc_examination_report FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_external_identity

模型：`accounts.ExternalIdentity`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| provider | character varying(16) | — | 否 | — |
| app_id | character varying(80) | — | 否 | — |
| subject | character varying(160) | — | 否 | — |
| user_id | bigint | FK | 是 | `adc_user.id` |
| revision | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_external_identity_pkey`：`PRIMARY KEY (id)`。
- `adc_external_identity_revision_check`：`CHECK ((revision >= 0))`。
- `adc_external_identity_user_id_2f1dc76e_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `external_identity_application_subject`：`UNIQUE (provider, app_id, subject)`。
- `identity_supported_provider`：`CHECK (((provider)::text = ANY ((ARRAY['LOCAL'::character varying, 'WECHAT_MINI'::character varying, 'WECHAT_WEB'::character varying, 'WECHAT_MP'::character varying, 'SMS'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_external_identity_pkey`：`CREATE UNIQUE INDEX adc_external_identity_pkey ON public.adc_external_identity USING btree (id)`。
- `adc_external_identity_user_id_2f1dc76e`：`CREATE INDEX adc_external_identity_user_id_2f1dc76e ON public.adc_external_identity USING btree (user_id)`。
- `external_identity_application_subject`：`CREATE UNIQUE INDEX external_identity_application_subject ON public.adc_external_identity USING btree (provider, app_id, subject)`。
- `one_sms_login_per_account`：`CREATE UNIQUE INDEX one_sms_login_per_account ON public.adc_external_identity USING btree (user_id) WHERE (((provider)::text = 'SMS'::text) AND (user_id IS NOT NULL))`。

跨表及历史触发器：


## adc_fund_allocation

模型：`finance.FundAllocation`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| transfer_id | bigint | FK | 否 | `adc_fund_transfer.id` |
| operation_id | uuid | UK | 否 | — |
| state | character varying(12) | — | 否 | — |
| total | numeric(16,2) | — | 否 | — |
| source_snapshot | jsonb | — | 否 | — |
| source_digest | character varying(64) | — | 否 | — |
| basis | character varying(500) | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_fund_allocation_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_fund_allocation_pkey`：`PRIMARY KEY (id)`。
- `adc_fund_allocation_prepared_by_id_e91636ec_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_allocation_reviewed_by_id_fa233391_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_allocation_transfer_id_72780d6c_fk_adc_fund_`：`FOREIGN KEY (transfer_id) REFERENCES adc_fund_transfer(id) DEFERRABLE INITIALLY DEFERRED`。
- `fund_allocation_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `fund_allocation_independent`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `fund_allocation_positive`：`CHECK ((total > (0)::numeric))`。
- `fund_allocation_review_metadata`：`CHECK (((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['CONFIRMED'::character varying, 'REJECTED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。

索引（含条件唯一索引）：

- `adc_fund_allocation_operation_id_key`：`CREATE UNIQUE INDEX adc_fund_allocation_operation_id_key ON public.adc_fund_allocation USING btree (operation_id)`。
- `adc_fund_allocation_pkey`：`CREATE UNIQUE INDEX adc_fund_allocation_pkey ON public.adc_fund_allocation USING btree (id)`。
- `adc_fund_allocation_prepared_by_id_e91636ec`：`CREATE INDEX adc_fund_allocation_prepared_by_id_e91636ec ON public.adc_fund_allocation USING btree (prepared_by_id)`。
- `adc_fund_allocation_reviewed_by_id_fa233391`：`CREATE INDEX adc_fund_allocation_reviewed_by_id_fa233391 ON public.adc_fund_allocation USING btree (reviewed_by_id)`。
- `adc_fund_allocation_transfer_id_72780d6c`：`CREATE INDEX adc_fund_allocation_transfer_id_72780d6c ON public.adc_fund_allocation USING btree (transfer_id)`。

跨表及历史触发器：

- `fund_allocation_complete`：`CREATE CONSTRAINT TRIGGER fund_allocation_complete AFTER INSERT ON public.adc_fund_allocation DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_fund_allocation_complete()`。
- `fund_allocation_guard`：`CREATE TRIGGER fund_allocation_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_fund_allocation FOR EACH ROW EXECUTE FUNCTION adc_guard_fund_allocation()`。

## adc_fund_allocation_line

模型：`finance.FundAllocationLine`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| allocation_id | bigint | FK | 否 | `adc_fund_allocation.id` |
| claim_id | bigint | FK | 否 | `adc_insurance_settlement.id` |
| amount | numeric(16,2) | — | 否 | — |

数据库约束：

- `adc_fund_allocation__allocation_id_c7bca508_fk_adc_fund_`：`FOREIGN KEY (allocation_id) REFERENCES adc_fund_allocation(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_allocation__claim_id_3473dbd5_fk_adc_insur`：`FOREIGN KEY (claim_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_allocation_line_pkey`：`PRIMARY KEY (id)`。
- `fund_allocation_line_positive`：`CHECK ((amount > (0)::numeric))`。
- `fund_allocation_once_per_claim`：`UNIQUE (allocation_id, claim_id)`。

索引（含条件唯一索引）：

- `adc_fund_allocation_line_allocation_id_c7bca508`：`CREATE INDEX adc_fund_allocation_line_allocation_id_c7bca508 ON public.adc_fund_allocation_line USING btree (allocation_id)`。
- `adc_fund_allocation_line_claim_id_3473dbd5`：`CREATE INDEX adc_fund_allocation_line_claim_id_3473dbd5 ON public.adc_fund_allocation_line USING btree (claim_id)`。
- `adc_fund_allocation_line_pkey`：`CREATE UNIQUE INDEX adc_fund_allocation_line_pkey ON public.adc_fund_allocation_line USING btree (id)`。
- `fund_allocation_once_per_claim`：`CREATE UNIQUE INDEX fund_allocation_once_per_claim ON public.adc_fund_allocation_line USING btree (allocation_id, claim_id)`。

跨表及历史触发器：

- `fund_allocation_line_guard`：`CREATE TRIGGER fund_allocation_line_guard AFTER INSERT OR DELETE OR UPDATE ON public.adc_fund_allocation_line FOR EACH ROW EXECUTE FUNCTION adc_guard_fund_allocation_line()`。

## adc_fund_issue

模型：`finance.FundIssue`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| claim_id | bigint | FK | 否 | `adc_insurance_settlement.id` |
| operation_id | uuid | UK | 否 | — |
| kind | character varying(16) | — | 否 | — |
| amount | numeric(16,2) | — | 是 | — |
| opened_by_id | bigint | FK | 否 | `adc_user.id` |
| opened_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_fund_issue_claim_id_a6db816a_fk_adc_insurance_settlement_id`：`FOREIGN KEY (claim_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_issue_opened_by_id_93036901_fk_adc_user_id`：`FOREIGN KEY (opened_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_issue_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_fund_issue_pkey`：`PRIMARY KEY (id)`。
- `fund_issue_amount`：`CHECK (((amount IS NULL) OR (amount >= (0)::numeric)))`。
- `fund_issue_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `fund_issue_kind`：`CHECK (((kind)::text = ANY ((ARRAY['NOT_RECEIVED'::character varying, 'SHORTFALL'::character varying, 'DEDUCTION'::character varying, 'UNKNOWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_fund_issue_claim_id_a6db816a`：`CREATE INDEX adc_fund_issue_claim_id_a6db816a ON public.adc_fund_issue USING btree (claim_id)`。
- `adc_fund_issue_opened_by_id_93036901`：`CREATE INDEX adc_fund_issue_opened_by_id_93036901 ON public.adc_fund_issue USING btree (opened_by_id)`。
- `adc_fund_issue_operation_id_key`：`CREATE UNIQUE INDEX adc_fund_issue_operation_id_key ON public.adc_fund_issue USING btree (operation_id)`。
- `adc_fund_issue_pkey`：`CREATE UNIQUE INDEX adc_fund_issue_pkey ON public.adc_fund_issue USING btree (id)`。

跨表及历史触发器：

- `fund_issue_complete`：`CREATE CONSTRAINT TRIGGER fund_issue_complete AFTER INSERT ON public.adc_fund_issue DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_fund_issue_complete()`。
- `fund_issue_history`：`CREATE TRIGGER fund_issue_history BEFORE DELETE OR UPDATE ON public.adc_fund_issue FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_fund_issue_event

模型：`finance.FundIssueEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| issue_id | bigint | FK | 否 | `adc_fund_issue.id` |
| sequence | integer | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| state | character varying(8) | — | 否 | — |
| owner_id | bigint | FK | 否 | `adc_user.id` |
| due_at | timestamp with time zone | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| basis | character varying(500) | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_fund_issue_event_actor_id_921aa921_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_issue_event_issue_id_ff590698_fk_adc_fund_issue_id`：`FOREIGN KEY (issue_id) REFERENCES adc_fund_issue(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_issue_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_fund_issue_event_owner_id_e3c5eb43_fk_adc_user_id`：`FOREIGN KEY (owner_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_issue_event_pkey`：`PRIMARY KEY (id)`。
- `adc_fund_issue_event_sequence_check`：`CHECK ((sequence >= 0))`。
- `fund_issue_event_sequence`：`UNIQUE (issue_id, sequence)`。
- `fund_issue_event_state`：`CHECK (((sequence >= 1) AND ((state)::text = ANY ((ARRAY['OPEN'::character varying, 'CLOSED'::character varying])::text[]))))`。

索引（含条件唯一索引）：

- `adc_fund_issue_event_actor_id_921aa921`：`CREATE INDEX adc_fund_issue_event_actor_id_921aa921 ON public.adc_fund_issue_event USING btree (actor_id)`。
- `adc_fund_issue_event_issue_id_ff590698`：`CREATE INDEX adc_fund_issue_event_issue_id_ff590698 ON public.adc_fund_issue_event USING btree (issue_id)`。
- `adc_fund_issue_event_operation_id_key`：`CREATE UNIQUE INDEX adc_fund_issue_event_operation_id_key ON public.adc_fund_issue_event USING btree (operation_id)`。
- `adc_fund_issue_event_owner_id_e3c5eb43`：`CREATE INDEX adc_fund_issue_event_owner_id_e3c5eb43 ON public.adc_fund_issue_event USING btree (owner_id)`。
- `adc_fund_issue_event_pkey`：`CREATE UNIQUE INDEX adc_fund_issue_event_pkey ON public.adc_fund_issue_event USING btree (id)`。
- `fund_issue_event_sequence`：`CREATE UNIQUE INDEX fund_issue_event_sequence ON public.adc_fund_issue_event USING btree (issue_id, sequence)`。

跨表及历史触发器：

- `fund_issue_event_history`：`CREATE TRIGGER fund_issue_event_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_fund_issue_event FOR EACH ROW EXECUTE FUNCTION adc_guard_fund_issue_event()`。

## adc_fund_transfer

模型：`finance.FundTransfer`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| line_id | bigint | FK | 否 | `adc_statement_line.id` |
| kind | character varying(8) | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| basis | character varying(500) | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_fund_transfer_line_id_d7bffdf4_fk_adc_statement_line_id`：`FOREIGN KEY (line_id) REFERENCES adc_statement_line(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_transfer_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_fund_transfer_pkey`：`PRIMARY KEY (id)`。
- `adc_fund_transfer_prepared_by_id_0659ea5a_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_fund_transfer_reviewed_by_id_60fd4166_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `fund_transfer_independent_review`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `fund_transfer_kind`：`CHECK (((kind)::text = ANY ((ARRAY['RECEIPT'::character varying, 'RETURN'::character varying])::text[])))`。
- `fund_transfer_review_metadata`：`CHECK (((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['CONFIRMED'::character varying, 'REJECTED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。

索引（含条件唯一索引）：

- `adc_fund_transfer_line_id_d7bffdf4`：`CREATE INDEX adc_fund_transfer_line_id_d7bffdf4 ON public.adc_fund_transfer USING btree (line_id)`。
- `adc_fund_transfer_operation_id_key`：`CREATE UNIQUE INDEX adc_fund_transfer_operation_id_key ON public.adc_fund_transfer USING btree (operation_id)`。
- `adc_fund_transfer_pkey`：`CREATE UNIQUE INDEX adc_fund_transfer_pkey ON public.adc_fund_transfer USING btree (id)`。
- `adc_fund_transfer_prepared_by_id_0659ea5a`：`CREATE INDEX adc_fund_transfer_prepared_by_id_0659ea5a ON public.adc_fund_transfer USING btree (prepared_by_id)`。
- `adc_fund_transfer_reviewed_by_id_60fd4166`：`CREATE INDEX adc_fund_transfer_reviewed_by_id_60fd4166 ON public.adc_fund_transfer USING btree (reviewed_by_id)`。
- `fund_transfer_active_line`：`CREATE UNIQUE INDEX fund_transfer_active_line ON public.adc_fund_transfer USING btree (line_id) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'CONFIRMED'::character varying])::text[]))`。

跨表及历史触发器：

- `fund_transfer_history`：`CREATE TRIGGER fund_transfer_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_fund_transfer FOR EACH ROW EXECUTE FUNCTION adc_guard_fund_transfer()`。
- `fund_transfer_statement_use`：`CREATE TRIGGER fund_transfer_statement_use AFTER INSERT OR UPDATE ON public.adc_fund_transfer FOR EACH ROW EXECUTE FUNCTION adc_sync_statement_use()`。

## adc_inbox_message

模型：`notifications.InboxMessage`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| event_id | bigint | FK | 否 | `adc_notification_outbox.id` |
| recipient_id | bigint | FK | 否 | `adc_user.id` |
| grant_id | bigint | FK | 否 | `adc_role_assignment.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| role | character varying(16) | — | 否 | — |
| delivered_at | timestamp with time zone | — | 否 | — |
| read_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_inbox_message_clinic_id_0cd4c427_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_inbox_message_event_id_d18878b9_fk_adc_notif`：`FOREIGN KEY (event_id) REFERENCES adc_notification_outbox(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_inbox_message_grant_id_d851c1ae_fk_adc_role_assignment_id`：`FOREIGN KEY (grant_id) REFERENCES adc_role_assignment(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_inbox_message_pkey`：`PRIMARY KEY (id)`。
- `adc_inbox_message_recipient_id_062919cc_fk_adc_user_id`：`FOREIGN KEY (recipient_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `inbox_event_grant_unique`：`UNIQUE (event_id, grant_id)`。
- `inbox_read_after_delivery`：`CHECK (((read_at IS NULL) OR (read_at >= delivered_at)))`。
- `inbox_role_valid`：`CHECK (((role)::text = ANY ((ARRAY['FRONT_DESK'::character varying, 'MANAGER'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_inbox_message_clinic_id_0cd4c427`：`CREATE INDEX adc_inbox_message_clinic_id_0cd4c427 ON public.adc_inbox_message USING btree (clinic_id)`。
- `adc_inbox_message_event_id_d18878b9`：`CREATE INDEX adc_inbox_message_event_id_d18878b9 ON public.adc_inbox_message USING btree (event_id)`。
- `adc_inbox_message_grant_id_d851c1ae`：`CREATE INDEX adc_inbox_message_grant_id_d851c1ae ON public.adc_inbox_message USING btree (grant_id)`。
- `adc_inbox_message_pkey`：`CREATE UNIQUE INDEX adc_inbox_message_pkey ON public.adc_inbox_message USING btree (id)`。
- `adc_inbox_message_recipient_id_062919cc`：`CREATE INDEX adc_inbox_message_recipient_id_062919cc ON public.adc_inbox_message USING btree (recipient_id)`。
- `inbox_event_grant_unique`：`CREATE UNIQUE INDEX inbox_event_grant_unique ON public.adc_inbox_message USING btree (event_id, grant_id)`。
- `inbox_scope_idx`：`CREATE INDEX inbox_scope_idx ON public.adc_inbox_message USING btree (recipient_id, clinic_id, role, read_at)`。

跨表及历史触发器：

- `inbox_ownership_guard`：`CREATE TRIGGER inbox_ownership_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_inbox_message FOR EACH ROW EXECUTE FUNCTION adc_inbox_ownership()`。

## adc_insurance_arrangement

模型：`insurance.ClinicArrangement`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| catalogue_id | bigint | FK | 否 | `adc_insurance_catalogue.id` |
| starts_on | date | — | 否 | — |
| ends_on | date | — | 否 | — |
| reference | character varying(80) | — | 否 | — |

数据库约束：

- `adc_insurance_arrang_catalogue_id_3d891229_fk_adc_insur`：`FOREIGN KEY (catalogue_id) REFERENCES adc_insurance_catalogue(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_arrang_prepared_by_id_04b404b5_fk_adc_user_`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_arrang_reviewed_by_id_d26ff951_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_arrangement_clinic_id_54003dcc_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_arrangement_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_arrangement_revision_check`：`CHECK ((revision >= 0))`。
- `clinicarrangement_independent`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `clinicarrangement_review_metadata`：`CHECK (((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND (revision = 0) AND ((state)::text = 'DRAFT'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND (revision >= 1) AND ((state)::text = ANY ((ARRAY['CONFIRMED'::character varying, 'REJECTED'::character varying, 'DISABLED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。
- `clinicarrangement_state`：`CHECK (((state)::text = ANY ((ARRAY['DRAFT'::character varying, 'CONFIRMED'::character varying, 'REJECTED'::character varying, 'DISABLED'::character varying])::text[])))`。
- `insurance_arrangement_dates`：`CHECK ((ends_on >= starts_on))`。
- `insurance_arrangement_no_overlap`：`EXCLUDE USING gist (clinic_id WITH =, daterange(starts_on, ends_on, '[]'::text) WITH &&) WHERE (((state)::text = 'CONFIRMED'::text))`。

索引（含条件唯一索引）：

- `adc_insurance_arrangement_catalogue_id_3d891229`：`CREATE INDEX adc_insurance_arrangement_catalogue_id_3d891229 ON public.adc_insurance_arrangement USING btree (catalogue_id)`。
- `adc_insurance_arrangement_clinic_id_54003dcc`：`CREATE INDEX adc_insurance_arrangement_clinic_id_54003dcc ON public.adc_insurance_arrangement USING btree (clinic_id)`。
- `adc_insurance_arrangement_pkey`：`CREATE UNIQUE INDEX adc_insurance_arrangement_pkey ON public.adc_insurance_arrangement USING btree (id)`。
- `adc_insurance_arrangement_prepared_by_id_04b404b5`：`CREATE INDEX adc_insurance_arrangement_prepared_by_id_04b404b5 ON public.adc_insurance_arrangement USING btree (prepared_by_id)`。
- `adc_insurance_arrangement_reviewed_by_id_d26ff951`：`CREATE INDEX adc_insurance_arrangement_reviewed_by_id_d26ff951 ON public.adc_insurance_arrangement USING btree (reviewed_by_id)`。
- `insurance_arrangement_no_overlap`：`CREATE INDEX insurance_arrangement_no_overlap ON public.adc_insurance_arrangement USING gist (clinic_id, daterange(starts_on, ends_on, '[]'::text)) WHERE ((state)::text = 'CONFIRMED'::text)`。

跨表及历史触发器：

- `insurance_arrangement_history`：`CREATE TRIGGER insurance_arrangement_history BEFORE DELETE OR UPDATE ON public.adc_insurance_arrangement FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_preparation()`。

## adc_insurance_cancellation

模型：`insurance.CancellationRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | UK / FK | 否 | `adc_insurance_settlement.id` |
| cancellation_id | uuid | UK | 否 | — |
| operation_id | uuid | UK | 否 | — |
| state | character varying(24) | — | 否 | — |
| revision | integer | — | 否 | — |
| simulation_mode | character varying(16) | — | 否 | — |
| source_snapshot | jsonb | — | 否 | — |
| source_digest | character varying(64) | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_insurance_cancel_prepared_by_id_0ea70162_fk_adc_user_`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_cancel_request_id_851d7a91_fk_adc_insur`：`FOREIGN KEY (request_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_cancellation_cancellation_id_key`：`UNIQUE (cancellation_id)`。
- `adc_insurance_cancellation_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_insurance_cancellation_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_cancellation_request_id_key`：`UNIQUE (request_id)`。
- `adc_insurance_cancellation_revision_check`：`CHECK ((revision >= 0))`。
- `insurance_cancellation_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `insurance_cancellation_mode`：`CHECK (((simulation_mode)::text = ANY ((ARRAY['ACCEPT'::character varying, 'LOST_SUCCESS'::character varying, 'PROCESSING'::character varying])::text[])))`。
- `insurance_cancellation_state`：`CHECK (((state)::text = ANY ((ARRAY['PROCESSING'::character varying, 'UNKNOWN'::character varying, 'AWAITING_REVIEW'::character varying, 'REVIEW_REJECTED'::character varying, 'CONFIRMED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_insurance_cancellation_cancellation_id_key`：`CREATE UNIQUE INDEX adc_insurance_cancellation_cancellation_id_key ON public.adc_insurance_cancellation USING btree (cancellation_id)`。
- `adc_insurance_cancellation_operation_id_key`：`CREATE UNIQUE INDEX adc_insurance_cancellation_operation_id_key ON public.adc_insurance_cancellation USING btree (operation_id)`。
- `adc_insurance_cancellation_pkey`：`CREATE UNIQUE INDEX adc_insurance_cancellation_pkey ON public.adc_insurance_cancellation USING btree (id)`。
- `adc_insurance_cancellation_prepared_by_id_0ea70162`：`CREATE INDEX adc_insurance_cancellation_prepared_by_id_0ea70162 ON public.adc_insurance_cancellation USING btree (prepared_by_id)`。
- `adc_insurance_cancellation_request_id_key`：`CREATE UNIQUE INDEX adc_insurance_cancellation_request_id_key ON public.adc_insurance_cancellation USING btree (request_id)`。

跨表及历史触发器：

- `insurance_cancellation_complete`：`CREATE CONSTRAINT TRIGGER insurance_cancellation_complete AFTER INSERT ON public.adc_insurance_cancellation DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_cancellation_complete()`。
- `insurance_cancellation_guard`：`CREATE TRIGGER insurance_cancellation_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_cancellation FOR EACH ROW EXECUTE FUNCTION adc_guard_cancellation()`。

## adc_insurance_cancellation_review

模型：`insurance.CancellationReview`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| cancellation_id | bigint | FK | 否 | `adc_insurance_cancellation.id` |
| operation_id | uuid | UK | 否 | — |
| sequence | integer | — | 否 | — |
| decision | character varying(8) | — | 否 | — |
| reviewed_by_id | bigint | FK | 否 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| clearance_snapshot | jsonb | — | 否 | — |

数据库约束：

- `adc_insurance_cancel_cancellation_id_bba6ea0f_fk_adc_insur`：`FOREIGN KEY (cancellation_id) REFERENCES adc_insurance_cancellation(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_cancel_reviewed_by_id_866fa7d7_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_cancellation_review_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_insurance_cancellation_review_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_cancellation_review_sequence_check`：`CHECK ((sequence >= 0))`。
- `insurance_cancellation_decision`：`CHECK ((((decision)::text = ANY ((ARRAY['APPROVE'::character varying, 'REJECT'::character varying])::text[])) AND (sequence >= 1)))`。
- `insurance_cancellation_review_seq`：`UNIQUE (cancellation_id, sequence)`。

索引（含条件唯一索引）：

- `adc_insurance_cancellation_review_cancellation_id_bba6ea0f`：`CREATE INDEX adc_insurance_cancellation_review_cancellation_id_bba6ea0f ON public.adc_insurance_cancellation_review USING btree (cancellation_id)`。
- `adc_insurance_cancellation_review_operation_id_key`：`CREATE UNIQUE INDEX adc_insurance_cancellation_review_operation_id_key ON public.adc_insurance_cancellation_review USING btree (operation_id)`。
- `adc_insurance_cancellation_review_pkey`：`CREATE UNIQUE INDEX adc_insurance_cancellation_review_pkey ON public.adc_insurance_cancellation_review USING btree (id)`。
- `adc_insurance_cancellation_review_reviewed_by_id_866fa7d7`：`CREATE INDEX adc_insurance_cancellation_review_reviewed_by_id_866fa7d7 ON public.adc_insurance_cancellation_review USING btree (reviewed_by_id)`。
- `insurance_cancellation_once_approved`：`CREATE UNIQUE INDEX insurance_cancellation_once_approved ON public.adc_insurance_cancellation_review USING btree (cancellation_id) WHERE ((decision)::text = 'APPROVE'::text)`。
- `insurance_cancellation_review_seq`：`CREATE UNIQUE INDEX insurance_cancellation_review_seq ON public.adc_insurance_cancellation_review USING btree (cancellation_id, sequence)`。

跨表及历史触发器：

- `insurance_cancellation_review_guard`：`CREATE TRIGGER insurance_cancellation_review_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_cancellation_review FOR EACH ROW EXECUTE FUNCTION adc_guard_cancellation_review()`。

## adc_insurance_catalogue

模型：`insurance.PolicyCatalogue`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| storage_key | character varying(255) | — | 否 | — |
| storage_sha256 | character varying(64) | — | 否 | — |
| storage_size | bigint | — | 是 | — |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| region | character varying(8) | — | 否 | — |
| version_code | character varying(40) | — | 否 | — |
| notice | character varying(120) | — | 否 | — |
| effective_on | date | — | 否 | — |
| source_url | character varying(500) | — | 否 | — |
| attachment_url | character varying(500) | — | 否 | — |
| source_format | character varying(24) | — | 否 | — |
| parser_version | character varying(32) | — | 否 | — |
| source_digest | character varying(64) | — | 否 | — |
| review_attempt | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_insurance_catalogue.id` |
| normalized_digest | character varying(64) | — | 否 | — |
| original_bytes | bytea | — | 否 | — |
| normalized_rows | jsonb | — | 否 | — |
| source_summary | jsonb | — | 否 | — |

数据库约束：

- `adc_insurance_catalo_previous_id_0000a899_fk_adc_insur`：`FOREIGN KEY (previous_id) REFERENCES adc_insurance_catalogue(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_catalogue_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_catalogue_prepared_by_id_01e734c9_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_catalogue_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_insurance_catalogue_review_attempt_check`：`CHECK ((review_attempt >= 0))`。
- `adc_insurance_catalogue_reviewed_by_id_9f128752_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_catalogue_revision_check`：`CHECK ((revision >= 0))`。
- `adc_insurance_catalogue_storage_size_check`：`CHECK ((storage_size >= 0))`。
- `insurance_policy_review_chain`：`CHECK ((((previous_id IS NULL) AND (review_attempt = 1)) OR ((previous_id IS NOT NULL) AND (review_attempt >= 2))))`。
- `insurance_policy_source_review`：`UNIQUE (source_digest, review_attempt)`。
- `insurance_policy_version_review`：`UNIQUE (region, version_code, review_attempt)`。
- `policycatalogue_independent`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `policycatalogue_review_metadata`：`CHECK (((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND (revision = 0) AND ((state)::text = 'DRAFT'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND (revision >= 1) AND ((state)::text = ANY ((ARRAY['CONFIRMED'::character varying, 'REJECTED'::character varying, 'DISABLED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。
- `policycatalogue_state`：`CHECK (((state)::text = ANY ((ARRAY['DRAFT'::character varying, 'CONFIRMED'::character varying, 'REJECTED'::character varying, 'DISABLED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_insurance_catalogue_pkey`：`CREATE UNIQUE INDEX adc_insurance_catalogue_pkey ON public.adc_insurance_catalogue USING btree (id)`。
- `adc_insurance_catalogue_prepared_by_id_01e734c9`：`CREATE INDEX adc_insurance_catalogue_prepared_by_id_01e734c9 ON public.adc_insurance_catalogue USING btree (prepared_by_id)`。
- `adc_insurance_catalogue_previous_id_key`：`CREATE UNIQUE INDEX adc_insurance_catalogue_previous_id_key ON public.adc_insurance_catalogue USING btree (previous_id)`。
- `adc_insurance_catalogue_reviewed_by_id_9f128752`：`CREATE INDEX adc_insurance_catalogue_reviewed_by_id_9f128752 ON public.adc_insurance_catalogue USING btree (reviewed_by_id)`。
- `adc_insurance_catalogue_source_digest_a012024c`：`CREATE INDEX adc_insurance_catalogue_source_digest_a012024c ON public.adc_insurance_catalogue USING btree (source_digest)`。
- `adc_insurance_catalogue_source_digest_a012024c_like`：`CREATE INDEX adc_insurance_catalogue_source_digest_a012024c_like ON public.adc_insurance_catalogue USING btree (source_digest varchar_pattern_ops)`。
- `insurance_policy_one_live`：`CREATE UNIQUE INDEX insurance_policy_one_live ON public.adc_insurance_catalogue USING btree (source_digest) WHERE ((state)::text = ANY ((ARRAY['DRAFT'::character varying, 'CONFIRMED'::character varying])::text[]))`。
- `insurance_policy_one_origin`：`CREATE UNIQUE INDEX insurance_policy_one_origin ON public.adc_insurance_catalogue USING btree (source_digest) WHERE (previous_id IS NULL)`。
- `insurance_policy_source_review`：`CREATE UNIQUE INDEX insurance_policy_source_review ON public.adc_insurance_catalogue USING btree (source_digest, review_attempt)`。
- `insurance_policy_version_review`：`CREATE UNIQUE INDEX insurance_policy_version_review ON public.adc_insurance_catalogue USING btree (region, version_code, review_attempt)`。

跨表及历史触发器：

- `insurance_catalogue_history`：`CREATE TRIGGER insurance_catalogue_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_catalogue FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_preparation()`。

## adc_insurance_eligibility

模型：`insurance.EligibilityFact`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| version | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_insurance_eligibility.id` |
| insured_region | character varying(8) | — | 否 | — |
| scheme | character varying(12) | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| starts_on | date | — | 否 | — |
| ends_on | date | — | 否 | — |
| reference | character varying(80) | — | 否 | — |
| basis | character varying(500) | — | 否 | — |
| source | character varying(24) | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_insurance_eligib_previous_id_077b38e9_fk_adc_insur`：`FOREIGN KEY (previous_id) REFERENCES adc_insurance_eligibility(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_eligib_recorded_by_id_89589a3e_fk_adc_user_`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_eligibility_clinic_id_7d3459e1_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_eligibility_patient_id_648783e8_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_eligibility_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_eligibility_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_insurance_eligibility_version_check`：`CHECK ((version >= 0))`。
- `insurance_eligibility_chain`：`CHECK ((((previous_id IS NULL) AND (version = 1)) OR ((previous_id IS NOT NULL) AND (version >= 2))))`。
- `insurance_eligibility_facts`：`CHECK (((ends_on >= starts_on) AND ((source)::text = 'LOCAL_SIMULATION'::text) AND (version >= 1)))`。
- `insurance_eligibility_values`：`CHECK ((((scheme)::text = ANY ((ARRAY['EMPLOYEE'::character varying, 'RESIDENT'::character varying, 'UNKNOWN'::character varying])::text[])) AND ((state)::text = ANY ((ARRAY['VERIFIED'::character varying, 'NOT_ELIGIBLE'::character varying, 'UNKNOWN'::character varying])::text[]))))`。
- `insurance_eligibility_version`：`UNIQUE (clinic_id, patient_id, version)`。

索引（含条件唯一索引）：

- `adc_insurance_eligibility_clinic_id_7d3459e1`：`CREATE INDEX adc_insurance_eligibility_clinic_id_7d3459e1 ON public.adc_insurance_eligibility USING btree (clinic_id)`。
- `adc_insurance_eligibility_patient_id_648783e8`：`CREATE INDEX adc_insurance_eligibility_patient_id_648783e8 ON public.adc_insurance_eligibility USING btree (patient_id)`。
- `adc_insurance_eligibility_pkey`：`CREATE UNIQUE INDEX adc_insurance_eligibility_pkey ON public.adc_insurance_eligibility USING btree (id)`。
- `adc_insurance_eligibility_previous_id_key`：`CREATE UNIQUE INDEX adc_insurance_eligibility_previous_id_key ON public.adc_insurance_eligibility USING btree (previous_id)`。
- `adc_insurance_eligibility_recorded_by_id_89589a3e`：`CREATE INDEX adc_insurance_eligibility_recorded_by_id_89589a3e ON public.adc_insurance_eligibility USING btree (recorded_by_id)`。
- `insurance_eligibility_latest`：`CREATE INDEX insurance_eligibility_latest ON public.adc_insurance_eligibility USING btree (clinic_id, patient_id, version DESC)`。
- `insurance_eligibility_version`：`CREATE UNIQUE INDEX insurance_eligibility_version ON public.adc_insurance_eligibility USING btree (clinic_id, patient_id, version)`。

跨表及历史触发器：

- `insurance_eligibility_history`：`CREATE TRIGGER insurance_eligibility_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_eligibility FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_eligibility()`。

## adc_insurance_event

模型：`insurance.InsuranceEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| catalogue_id | bigint | FK | 是 | `adc_insurance_catalogue.id` |
| arrangement_id | bigint | FK | 是 | `adc_insurance_arrangement.id` |
| mapping_id | bigint | FK | 是 | `adc_insurance_fee_mapping.id` |
| eligibility_id | bigint | FK | 是 | `adc_insurance_eligibility.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_insurance_event_actor_id_a22e023a_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_event_arrangement_id_e7bcd385_fk_adc_insur`：`FOREIGN KEY (arrangement_id) REFERENCES adc_insurance_arrangement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_event_catalogue_id_262e3476_fk_adc_insur`：`FOREIGN KEY (catalogue_id) REFERENCES adc_insurance_catalogue(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_event_eligibility_id_18111a9f_fk_adc_insur`：`FOREIGN KEY (eligibility_id) REFERENCES adc_insurance_eligibility(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_event_mapping_id_2ab7ae76_fk_adc_insur`：`FOREIGN KEY (mapping_id) REFERENCES adc_insurance_fee_mapping(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_insurance_event_pkey`：`PRIMARY KEY (id)`。
- `insurance_event_one_subject`：`CHECK ((((arrangement_id IS NULL) AND (catalogue_id IS NOT NULL) AND (eligibility_id IS NULL) AND (mapping_id IS NULL)) OR ((arrangement_id IS NOT NULL) AND (catalogue_id IS NULL) AND (eligibility_id IS NULL) AND (mapping_id IS NULL)) OR ((arrangement_id IS NULL) AND (catalogue_id IS NULL) AND (eligibility_id IS NULL) AND (mapping_id IS NOT NULL)) OR ((arrangement_id IS NULL) AND (catalogue_id IS NULL) AND (eligibility_id IS NOT NULL) AND (mapping_id IS NULL))))`。

索引（含条件唯一索引）：

- `adc_insurance_event_actor_id_a22e023a`：`CREATE INDEX adc_insurance_event_actor_id_a22e023a ON public.adc_insurance_event USING btree (actor_id)`。
- `adc_insurance_event_arrangement_id_e7bcd385`：`CREATE INDEX adc_insurance_event_arrangement_id_e7bcd385 ON public.adc_insurance_event USING btree (arrangement_id)`。
- `adc_insurance_event_catalogue_id_262e3476`：`CREATE INDEX adc_insurance_event_catalogue_id_262e3476 ON public.adc_insurance_event USING btree (catalogue_id)`。
- `adc_insurance_event_eligibility_id_18111a9f`：`CREATE INDEX adc_insurance_event_eligibility_id_18111a9f ON public.adc_insurance_event USING btree (eligibility_id)`。
- `adc_insurance_event_mapping_id_2ab7ae76`：`CREATE INDEX adc_insurance_event_mapping_id_2ab7ae76 ON public.adc_insurance_event USING btree (mapping_id)`。
- `adc_insurance_event_operation_id_key`：`CREATE UNIQUE INDEX adc_insurance_event_operation_id_key ON public.adc_insurance_event USING btree (operation_id)`。
- `adc_insurance_event_pkey`：`CREATE UNIQUE INDEX adc_insurance_event_pkey ON public.adc_insurance_event USING btree (id)`。

跨表及历史触发器：

- `insurance_event_history`：`CREATE TRIGGER insurance_event_history BEFORE DELETE OR UPDATE ON public.adc_insurance_event FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_insurance_fee_mapping

模型：`insurance.FeeMapping`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| treatment_type_id | bigint | FK | 否 | `adc_treatment_type.id` |
| policy_item_id | bigint | FK | 否 | `adc_insurance_policy_item.id` |
| fee_snapshot | jsonb | — | 否 | — |
| policy_units_per_fee | numeric(12,4) | — | 否 | — |
| compatibility_basis | character varying(500) | — | 否 | — |

数据库约束：

- `adc_insurance_fee_ma_policy_item_id_f717116f_fk_adc_insur`：`FOREIGN KEY (policy_item_id) REFERENCES adc_insurance_policy_item(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_fee_ma_prepared_by_id_e768435f_fk_adc_user_`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_fee_ma_reviewed_by_id_d8550e1f_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_fee_ma_treatment_type_id_ed0f2b5e_fk_adc_treat`：`FOREIGN KEY (treatment_type_id) REFERENCES adc_treatment_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_fee_mapping_clinic_id_1f4a93d9_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_fee_mapping_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_fee_mapping_revision_check`：`CHECK ((revision >= 0))`。
- `feemapping_independent`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `feemapping_review_metadata`：`CHECK (((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND (revision = 0) AND ((state)::text = 'DRAFT'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND (revision >= 1) AND ((state)::text = ANY ((ARRAY['CONFIRMED'::character varying, 'REJECTED'::character varying, 'DISABLED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text)))))`。
- `feemapping_state`：`CHECK (((state)::text = ANY ((ARRAY['DRAFT'::character varying, 'CONFIRMED'::character varying, 'REJECTED'::character varying, 'DISABLED'::character varying])::text[])))`。
- `insurance_mapping_quantity`：`CHECK ((policy_units_per_fee > (0)::numeric))`。

索引（含条件唯一索引）：

- `adc_insurance_fee_mapping_clinic_id_1f4a93d9`：`CREATE INDEX adc_insurance_fee_mapping_clinic_id_1f4a93d9 ON public.adc_insurance_fee_mapping USING btree (clinic_id)`。
- `adc_insurance_fee_mapping_pkey`：`CREATE UNIQUE INDEX adc_insurance_fee_mapping_pkey ON public.adc_insurance_fee_mapping USING btree (id)`。
- `adc_insurance_fee_mapping_policy_item_id_f717116f`：`CREATE INDEX adc_insurance_fee_mapping_policy_item_id_f717116f ON public.adc_insurance_fee_mapping USING btree (policy_item_id)`。
- `adc_insurance_fee_mapping_prepared_by_id_e768435f`：`CREATE INDEX adc_insurance_fee_mapping_prepared_by_id_e768435f ON public.adc_insurance_fee_mapping USING btree (prepared_by_id)`。
- `adc_insurance_fee_mapping_reviewed_by_id_d8550e1f`：`CREATE INDEX adc_insurance_fee_mapping_reviewed_by_id_d8550e1f ON public.adc_insurance_fee_mapping USING btree (reviewed_by_id)`。
- `adc_insurance_fee_mapping_treatment_type_id_ed0f2b5e`：`CREATE INDEX adc_insurance_fee_mapping_treatment_type_id_ed0f2b5e ON public.adc_insurance_fee_mapping USING btree (treatment_type_id)`。
- `insurance_one_fee_mapping`：`CREATE UNIQUE INDEX insurance_one_fee_mapping ON public.adc_insurance_fee_mapping USING btree (clinic_id, treatment_type_id) WHERE ((state)::text = 'CONFIRMED'::text)`。

跨表及历史触发器：

- `insurance_mapping_history`：`CREATE TRIGGER insurance_mapping_history BEFORE DELETE OR UPDATE ON public.adc_insurance_fee_mapping FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_preparation()`。

## adc_insurance_policy_item

模型：`insurance.PolicyItem`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| catalogue_id | bigint | FK | 否 | `adc_insurance_catalogue.id` |
| code | character varying(15) | — | 否 | — |
| name | character varying(160) | — | 否 | — |
| unit | character varying(120) | — | 是 | — |
| payment_class | character varying(16) | — | 否 | — |
| pre_self_pay_percent | numeric(5,2) | — | 是 | — |
| review_state | character varying(24) | — | 否 | — |
| source_rows | jsonb | — | 否 | — |
| raw_cells | jsonb | — | 否 | — |

数据库约束：

- `adc_insurance_policy_catalogue_id_83d74ea7_fk_adc_insur`：`FOREIGN KEY (catalogue_id) REFERENCES adc_insurance_catalogue(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_policy_item_pkey`：`PRIMARY KEY (id)`。
- `insurance_policy_class`：`CHECK (((payment_class)::text = ANY ((ARRAY['A'::character varying, 'B'::character varying, 'NOT_PAYABLE'::character varying, 'UNKNOWN'::character varying])::text[])))`。
- `insurance_policy_code`：`UNIQUE (catalogue_id, code)`。
- `insurance_policy_share`：`CHECK (((pre_self_pay_percent IS NULL) OR ((pre_self_pay_percent >= (0)::numeric) AND (pre_self_pay_percent <= (100)::numeric))))`。

索引（含条件唯一索引）：

- `adc_insurance_policy_item_catalogue_id_83d74ea7`：`CREATE INDEX adc_insurance_policy_item_catalogue_id_83d74ea7 ON public.adc_insurance_policy_item USING btree (catalogue_id)`。
- `adc_insurance_policy_item_pkey`：`CREATE UNIQUE INDEX adc_insurance_policy_item_pkey ON public.adc_insurance_policy_item USING btree (id)`。
- `insurance_policy_code`：`CREATE UNIQUE INDEX insurance_policy_code ON public.adc_insurance_policy_item USING btree (catalogue_id, code)`。

跨表及历史触发器：

- `insurance_policy_item_history`：`CREATE TRIGGER insurance_policy_item_history BEFORE DELETE OR UPDATE ON public.adc_insurance_policy_item FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_insurance_reversal

模型：`insurance.ReversalOutcome`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| cancellation_id | bigint | UK / FK | 否 | `adc_insurance_cancellation.id` |
| reference | character varying(80) | UK | 否 | — |
| result | character varying(12) | — | 否 | — |
| payload | jsonb | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_insurance_revers_cancellation_id_446e533c_fk_adc_insur`：`FOREIGN KEY (cancellation_id) REFERENCES adc_insurance_cancellation(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_reversal_cancellation_id_key`：`UNIQUE (cancellation_id)`。
- `adc_insurance_reversal_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_reversal_reference_key`：`UNIQUE (reference)`。
- `insurance_reversal_result`：`CHECK (((result)::text = 'REVERSED'::text))`。

索引（含条件唯一索引）：

- `adc_insurance_reversal_cancellation_id_key`：`CREATE UNIQUE INDEX adc_insurance_reversal_cancellation_id_key ON public.adc_insurance_reversal USING btree (cancellation_id)`。
- `adc_insurance_reversal_pkey`：`CREATE UNIQUE INDEX adc_insurance_reversal_pkey ON public.adc_insurance_reversal USING btree (id)`。
- `adc_insurance_reversal_reference_a1005a3b_like`：`CREATE INDEX adc_insurance_reversal_reference_a1005a3b_like ON public.adc_insurance_reversal USING btree (reference varchar_pattern_ops)`。
- `adc_insurance_reversal_reference_key`：`CREATE UNIQUE INDEX adc_insurance_reversal_reference_key ON public.adc_insurance_reversal USING btree (reference)`。

跨表及历史触发器：

- `insurance_reversal_guard`：`CREATE TRIGGER insurance_reversal_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_reversal FOR EACH ROW EXECUTE FUNCTION adc_guard_reversal()`。

## adc_insurance_settlement

模型：`insurance.SettlementRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | uuid | UK | 否 | — |
| operation_id | uuid | UK | 否 | — |
| invoice_id | bigint | FK | 否 | `adc_invoice.id` |
| record_version_id | bigint | FK | 否 | `adc_visit_record_version.id` |
| arrangement_id | bigint | FK | 否 | `adc_insurance_arrangement.id` |
| eligibility_id | bigint | FK | 否 | `adc_insurance_eligibility.id` |
| service_on | date | — | 否 | — |
| currency | character varying(3) | — | 否 | — |
| gross_amount | numeric(16,2) | — | 否 | — |
| patient_cash | numeric(16,2) | — | 否 | — |
| personal_account | numeric(16,2) | — | 否 | — |
| fund_amount | numeric(16,2) | — | 否 | — |
| source_snapshot | jsonb | — | 否 | — |
| source_digest | character varying(64) | — | 否 | — |
| simulation_mode | character varying(16) | — | 否 | — |
| state | character varying(24) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_insurance_settle_arrangement_id_06779c4f_fk_adc_insur`：`FOREIGN KEY (arrangement_id) REFERENCES adc_insurance_arrangement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settle_eligibility_id_6778c228_fk_adc_insur`：`FOREIGN KEY (eligibility_id) REFERENCES adc_insurance_eligibility(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settle_record_version_id_0b70cf6d_fk_adc_visit`：`FOREIGN KEY (record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_created_by_id_df807ce9_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_invoice_id_646e5e2a_fk_adc_invoice_id`：`FOREIGN KEY (invoice_id) REFERENCES adc_invoice(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_insurance_settlement_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_insurance_settlement_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_settlement_request_id_key`：`UNIQUE (request_id)`。
- `insurance_settlement_cny`：`CHECK (((currency)::text = 'CNY'::text))`。
- `insurance_settlement_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `insurance_settlement_split`：`CHECK (((fund_amount >= (0)::numeric) AND (gross_amount > (0)::numeric) AND (patient_cash >= (0)::numeric) AND (personal_account >= (0)::numeric) AND (gross_amount = ((patient_cash + personal_account) + fund_amount))))`。
- `insurance_settlement_state`：`CHECK (((state)::text = ANY ((ARRAY['PROCESSING'::character varying, 'UNKNOWN'::character varying, 'AWAITING_REVIEW'::character varying, 'CONFIRMED'::character varying, 'REVIEW_REJECTED'::character varying, 'DECLINED'::character varying, 'CANCEL_PENDING'::character varying, 'CANCELLED'::character varying])::text[])))`。
- `insurance_simulation_mode`：`CHECK (((simulation_mode)::text = ANY ((ARRAY['ACCEPT'::character varying, 'LOST_SUCCESS'::character varying, 'PROCESSING'::character varying, 'DECLINE'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_insurance_settlement_arrangement_id_06779c4f`：`CREATE INDEX adc_insurance_settlement_arrangement_id_06779c4f ON public.adc_insurance_settlement USING btree (arrangement_id)`。
- `adc_insurance_settlement_created_by_id_df807ce9`：`CREATE INDEX adc_insurance_settlement_created_by_id_df807ce9 ON public.adc_insurance_settlement USING btree (created_by_id)`。
- `adc_insurance_settlement_eligibility_id_6778c228`：`CREATE INDEX adc_insurance_settlement_eligibility_id_6778c228 ON public.adc_insurance_settlement USING btree (eligibility_id)`。
- `adc_insurance_settlement_invoice_id_646e5e2a`：`CREATE INDEX adc_insurance_settlement_invoice_id_646e5e2a ON public.adc_insurance_settlement USING btree (invoice_id)`。
- `adc_insurance_settlement_operation_id_key`：`CREATE UNIQUE INDEX adc_insurance_settlement_operation_id_key ON public.adc_insurance_settlement USING btree (operation_id)`。
- `adc_insurance_settlement_pkey`：`CREATE UNIQUE INDEX adc_insurance_settlement_pkey ON public.adc_insurance_settlement USING btree (id)`。
- `adc_insurance_settlement_record_version_id_0b70cf6d`：`CREATE INDEX adc_insurance_settlement_record_version_id_0b70cf6d ON public.adc_insurance_settlement USING btree (record_version_id)`。
- `adc_insurance_settlement_request_id_key`：`CREATE UNIQUE INDEX adc_insurance_settlement_request_id_key ON public.adc_insurance_settlement USING btree (request_id)`。
- `insurance_one_active_settlement`：`CREATE UNIQUE INDEX insurance_one_active_settlement ON public.adc_insurance_settlement USING btree (invoice_id) WHERE ((state)::text = ANY ((ARRAY['PROCESSING'::character varying, 'UNKNOWN'::character varying, 'AWAITING_REVIEW'::character varying, 'CONFIRMED'::character varying, 'REVIEW_REJECTED'::character varying, 'CANCEL_PENDING'::character varying])::text[]))`。

跨表及历史触发器：

- `insurance_settlement_complete`：`CREATE CONSTRAINT TRIGGER insurance_settlement_complete AFTER INSERT ON public.adc_insurance_settlement DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_insurance_totals()`。
- `insurance_settlement_guard`：`CREATE TRIGGER insurance_settlement_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_settlement FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_settlement()`。

## adc_insurance_settlement_event

模型：`insurance.SettlementEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | FK | 否 | `adc_insurance_settlement.id` |
| sequence | integer | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| action | character varying(32) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_insurance_settle_request_id_8b600da4_fk_adc_insur`：`FOREIGN KEY (request_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_event_actor_id_03fb053e_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_insurance_settlement_event_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_settlement_event_sequence_check`：`CHECK ((sequence >= 0))`。
- `insurance_settlement_event_order`：`CHECK ((sequence >= 1))`。
- `insurance_settlement_event_seq`：`UNIQUE (request_id, sequence)`。

索引（含条件唯一索引）：

- `adc_insurance_settlement_event_actor_id_03fb053e`：`CREATE INDEX adc_insurance_settlement_event_actor_id_03fb053e ON public.adc_insurance_settlement_event USING btree (actor_id)`。
- `adc_insurance_settlement_event_operation_id_key`：`CREATE UNIQUE INDEX adc_insurance_settlement_event_operation_id_key ON public.adc_insurance_settlement_event USING btree (operation_id)`。
- `adc_insurance_settlement_event_pkey`：`CREATE UNIQUE INDEX adc_insurance_settlement_event_pkey ON public.adc_insurance_settlement_event USING btree (id)`。
- `adc_insurance_settlement_event_request_id_8b600da4`：`CREATE INDEX adc_insurance_settlement_event_request_id_8b600da4 ON public.adc_insurance_settlement_event USING btree (request_id)`。
- `insurance_settlement_event_seq`：`CREATE UNIQUE INDEX insurance_settlement_event_seq ON public.adc_insurance_settlement_event USING btree (request_id, sequence)`。

跨表及历史触发器：

- `insurance_settlement_event_history`：`CREATE TRIGGER insurance_settlement_event_history BEFORE DELETE OR UPDATE ON public.adc_insurance_settlement_event FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_insurance_settlement_line

模型：`insurance.SettlementLine`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | FK | 否 | `adc_insurance_settlement.id` |
| treatment_record_id | bigint | FK | 否 | `adc_treatment_record.id` |
| line_no | integer | — | 否 | — |
| mapping_id | bigint | FK | 是 | `adc_insurance_fee_mapping.id` |
| source_snapshot | jsonb | — | 否 | — |
| policy_quantity | numeric(24,7) | — | 是 | — |
| fund_limit | numeric(16,2) | — | 否 | — |
| gross_amount | numeric(16,2) | — | 否 | — |
| patient_cash | numeric(16,2) | — | 否 | — |
| personal_account | numeric(16,2) | — | 否 | — |
| fund_amount | numeric(16,2) | — | 否 | — |
| exception | character varying(200) | — | 否 | — |

数据库约束：

- `adc_insurance_settle_mapping_id_0e6cc7c2_fk_adc_insur`：`FOREIGN KEY (mapping_id) REFERENCES adc_insurance_fee_mapping(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settle_request_id_e05f23da_fk_adc_insur`：`FOREIGN KEY (request_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settle_treatment_record_id_d10e2c02_fk_adc_treat`：`FOREIGN KEY (treatment_record_id) REFERENCES adc_treatment_record(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_line_line_no_check`：`CHECK ((line_no >= 0))`。
- `adc_insurance_settlement_line_pkey`：`PRIMARY KEY (id)`。
- `insurance_line_quantity`：`CHECK (((policy_quantity IS NULL) OR (policy_quantity > (0)::numeric)))`。
- `insurance_line_split`：`CHECK (((fund_amount >= (0)::numeric) AND (fund_amount <= fund_limit) AND (fund_limit >= (0)::numeric) AND (gross_amount >= (0)::numeric) AND (line_no >= 1) AND (patient_cash >= (0)::numeric) AND (personal_account >= (0)::numeric) AND (gross_amount = ((patient_cash + personal_account) + fund_amount))))`。
- `insurance_settlement_line_no`：`UNIQUE (request_id, line_no)`。
- `insurance_settlement_source_line`：`UNIQUE (request_id, treatment_record_id)`。

索引（含条件唯一索引）：

- `adc_insurance_settlement_line_mapping_id_0e6cc7c2`：`CREATE INDEX adc_insurance_settlement_line_mapping_id_0e6cc7c2 ON public.adc_insurance_settlement_line USING btree (mapping_id)`。
- `adc_insurance_settlement_line_pkey`：`CREATE UNIQUE INDEX adc_insurance_settlement_line_pkey ON public.adc_insurance_settlement_line USING btree (id)`。
- `adc_insurance_settlement_line_request_id_e05f23da`：`CREATE INDEX adc_insurance_settlement_line_request_id_e05f23da ON public.adc_insurance_settlement_line USING btree (request_id)`。
- `adc_insurance_settlement_line_treatment_record_id_d10e2c02`：`CREATE INDEX adc_insurance_settlement_line_treatment_record_id_d10e2c02 ON public.adc_insurance_settlement_line USING btree (treatment_record_id)`。
- `insurance_settlement_line_no`：`CREATE UNIQUE INDEX insurance_settlement_line_no ON public.adc_insurance_settlement_line USING btree (request_id, line_no)`。
- `insurance_settlement_source_line`：`CREATE UNIQUE INDEX insurance_settlement_source_line ON public.adc_insurance_settlement_line USING btree (request_id, treatment_record_id)`。

跨表及历史触发器：

- `insurance_settlement_line_guard`：`CREATE TRIGGER insurance_settlement_line_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_settlement_line FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_line()`。

## adc_insurance_settlement_review

模型：`insurance.SettlementReview`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | UK / FK | 否 | `adc_insurance_settlement.id` |
| operation_id | uuid | UK | 否 | — |
| reviewed_by_id | bigint | FK | 否 | `adc_user.id` |
| decision | character varying(8) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| source_digest | character varying(64) | — | 否 | — |
| reviewed_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_insurance_settle_request_id_d2cccea6_fk_adc_insur`：`FOREIGN KEY (request_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settle_reviewed_by_id_bf507820_fk_adc_user_`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_settlement_review_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_insurance_settlement_review_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_settlement_review_request_id_key`：`UNIQUE (request_id)`。
- `insurance_settlement_review`：`CHECK (((decision)::text = ANY ((ARRAY['APPROVE'::character varying, 'REJECT'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_insurance_settlement_review_operation_id_key`：`CREATE UNIQUE INDEX adc_insurance_settlement_review_operation_id_key ON public.adc_insurance_settlement_review USING btree (operation_id)`。
- `adc_insurance_settlement_review_pkey`：`CREATE UNIQUE INDEX adc_insurance_settlement_review_pkey ON public.adc_insurance_settlement_review USING btree (id)`。
- `adc_insurance_settlement_review_request_id_key`：`CREATE UNIQUE INDEX adc_insurance_settlement_review_request_id_key ON public.adc_insurance_settlement_review USING btree (request_id)`。
- `adc_insurance_settlement_review_reviewed_by_id_bf507820`：`CREATE INDEX adc_insurance_settlement_review_reviewed_by_id_bf507820 ON public.adc_insurance_settlement_review USING btree (reviewed_by_id)`。

跨表及历史触发器：

- `insurance_settlement_review_guard`：`CREATE TRIGGER insurance_settlement_review_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_settlement_review FOR EACH ROW EXECUTE FUNCTION adc_guard_settlement_review()`。

## adc_insurance_simulation

模型：`insurance.SimulationOutcome`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | UK / FK | 否 | `adc_insurance_settlement.id` |
| reference | character varying(80) | UK | 否 | — |
| request_digest | character varying(64) | — | 否 | — |
| result | character varying(12) | — | 否 | — |
| payload | jsonb | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_insurance_simula_request_id_e30a0a36_fk_adc_insur`：`FOREIGN KEY (request_id) REFERENCES adc_insurance_settlement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_insurance_simulation_pkey`：`PRIMARY KEY (id)`。
- `adc_insurance_simulation_reference_key`：`UNIQUE (reference)`。
- `adc_insurance_simulation_request_id_key`：`UNIQUE (request_id)`。
- `insurance_simulation_result`：`CHECK (((result)::text = ANY ((ARRAY['ACCEPTED'::character varying, 'DECLINED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_insurance_simulation_pkey`：`CREATE UNIQUE INDEX adc_insurance_simulation_pkey ON public.adc_insurance_simulation USING btree (id)`。
- `adc_insurance_simulation_reference_e71f4027_like`：`CREATE INDEX adc_insurance_simulation_reference_e71f4027_like ON public.adc_insurance_simulation USING btree (reference varchar_pattern_ops)`。
- `adc_insurance_simulation_reference_key`：`CREATE UNIQUE INDEX adc_insurance_simulation_reference_key ON public.adc_insurance_simulation USING btree (reference)`。
- `adc_insurance_simulation_request_id_key`：`CREATE UNIQUE INDEX adc_insurance_simulation_request_id_key ON public.adc_insurance_simulation USING btree (request_id)`。

跨表及历史触发器：

- `insurance_simulation_guard`：`CREATE TRIGGER insurance_simulation_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_insurance_simulation FOR EACH ROW EXECUTE FUNCTION adc_guard_insurance_outcome()`。

## adc_invoice

模型：`care.Invoice`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| invoice_no | character varying(40) | UK | 否 | — |
| visit_id | bigint | UK / FK | 否 | `adc_visit.id` |
| current_record_version_id | bigint | UK / FK | 否 | `adc_visit_record_version.id` |
| first_issued_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_invoice_current_record_versi_f441c74e_fk_adc_visit`：`FOREIGN KEY (current_record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_invoice_current_record_version_id_key`：`UNIQUE (current_record_version_id)`。
- `adc_invoice_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `adc_invoice_invoice_no_key`：`UNIQUE (invoice_no)`。
- `adc_invoice_pkey`：`PRIMARY KEY (id)`。
- `adc_invoice_visit_id_e82f7f85_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_invoice_visit_id_key`：`UNIQUE (visit_id)`。
- `invoice_correction_approval`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `invoice_medication_publication`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `invoice_same_visit_fk`：`FOREIGN KEY (current_record_version_id, visit_id) REFERENCES adc_visit_record_version(id, visit_id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_invoice_current_record_version_id_key`：`CREATE UNIQUE INDEX adc_invoice_current_record_version_id_key ON public.adc_invoice USING btree (current_record_version_id)`。
- `adc_invoice_invoice_no_9355305d_like`：`CREATE INDEX adc_invoice_invoice_no_9355305d_like ON public.adc_invoice USING btree (invoice_no varchar_pattern_ops)`。
- `adc_invoice_invoice_no_key`：`CREATE UNIQUE INDEX adc_invoice_invoice_no_key ON public.adc_invoice USING btree (invoice_no)`。
- `adc_invoice_pkey`：`CREATE UNIQUE INDEX adc_invoice_pkey ON public.adc_invoice USING btree (id)`。
- `adc_invoice_visit_id_key`：`CREATE UNIQUE INDEX adc_invoice_visit_id_key ON public.adc_invoice USING btree (visit_id)`。

跨表及历史触发器：

- `adc_invoice_final_consistency`：`CREATE CONSTRAINT TRIGGER adc_invoice_final_consistency AFTER INSERT OR DELETE OR UPDATE ON public.adc_invoice DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_visit_final()`。
- `invoice_correction_approval`：`CREATE CONSTRAINT TRIGGER invoice_correction_approval AFTER INSERT OR UPDATE ON public.adc_invoice DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_validate_correction_publication()`。
- `invoice_medication_publication`：`CREATE CONSTRAINT TRIGGER invoice_medication_publication AFTER INSERT OR UPDATE ON public.adc_invoice DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_invoice_medication()`。

## adc_lab_case

模型：`clinical.LabCase`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| case_no | character varying(40) | UK | 否 | — |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| step_version_id | bigint | FK | 否 | `adc_plan_step_version.id` |
| requester_id | bigint | FK | 否 | `adc_user.id` |
| requested_at | timestamp with time zone | — | 否 | — |
| work_kind | character varying(16) | — | 否 | — |
| specification | character varying(3000) | — | 否 | — |
| vendor_name | character varying(120) | — | 否 | — |
| logistics_note | character varying(500) | — | 否 | — |
| needed_on | date | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| cycle | integer | — | 否 | — |
| coordinator_id | bigint | FK | 是 | `adc_user.id` |
| followup_due_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_lab_case_case_no_key`：`UNIQUE (case_no)`。
- `adc_lab_case_coordinator_id_54061790_fk_adc_user_id`：`FOREIGN KEY (coordinator_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_case_cycle_check`：`CHECK ((cycle >= 0))`。
- `adc_lab_case_pkey`：`PRIMARY KEY (id)`。
- `adc_lab_case_requester_id_537fc367_fk_adc_user_id`：`FOREIGN KEY (requester_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_case_revision_check`：`CHECK ((revision >= 0))`。
- `adc_lab_case_source_record_id_7585139a_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_case_step_version_id_cde7f995_fk_adc_plan_`：`FOREIGN KEY (step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `lab_acceptance_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `lab_case_kind_valid`：`CHECK (((work_kind)::text = ANY ((ARRAY['RESTORATION'::character varying, 'PROSTHESIS'::character varying, 'APPLIANCE'::character varying, 'OTHER'::character varying])::text[])))`。
- `lab_case_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['REQUESTED'::character varying, 'DISPATCHED'::character varying, 'RECEIVED'::character varying, 'ACCEPTED'::character varying, 'REWORK'::character varying, 'WITHDRAWN'::character varying])::text[])))`。
- `lab_coordination_owner_due`：`CHECK ((((coordinator_id IS NULL) AND (followup_due_at IS NULL) AND ((state)::text = ANY ((ARRAY['REQUESTED'::character varying, 'WITHDRAWN'::character varying])::text[]))) OR ((coordinator_id IS NOT NULL) AND (followup_due_at IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_lab_case_case_no_6d7866b7_like`：`CREATE INDEX adc_lab_case_case_no_6d7866b7_like ON public.adc_lab_case USING btree (case_no varchar_pattern_ops)`。
- `adc_lab_case_case_no_key`：`CREATE UNIQUE INDEX adc_lab_case_case_no_key ON public.adc_lab_case USING btree (case_no)`。
- `adc_lab_case_coordinator_id_54061790`：`CREATE INDEX adc_lab_case_coordinator_id_54061790 ON public.adc_lab_case USING btree (coordinator_id)`。
- `adc_lab_case_pkey`：`CREATE UNIQUE INDEX adc_lab_case_pkey ON public.adc_lab_case USING btree (id)`。
- `adc_lab_case_requester_id_537fc367`：`CREATE INDEX adc_lab_case_requester_id_537fc367 ON public.adc_lab_case USING btree (requester_id)`。
- `adc_lab_case_source_record_id_7585139a`：`CREATE INDEX adc_lab_case_source_record_id_7585139a ON public.adc_lab_case USING btree (source_record_id)`。
- `adc_lab_case_step_version_id_cde7f995`：`CREATE INDEX adc_lab_case_step_version_id_cde7f995 ON public.adc_lab_case USING btree (step_version_id)`。

跨表及历史触发器：

- `lab_acceptance_consistency`：`CREATE CONSTRAINT TRIGGER lab_acceptance_consistency AFTER INSERT OR UPDATE ON public.adc_lab_case DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_lab_acceptance()`。
- `lab_case_identity_retained`：`CREATE TRIGGER lab_case_identity_retained BEFORE DELETE OR UPDATE ON public.adc_lab_case FOR EACH ROW EXECUTE FUNCTION adc_lab_case_identity_guard()`。

## adc_lab_event

模型：`clinical.LabEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| case_id | bigint | FK | 否 | `adc_lab_case.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| action | character varying(32) | — | 否 | — |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| review_id | bigint | FK | 是 | `adc_lab_review.id` |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_lab_event_actor_id_2f0d75af_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_event_case_id_61c987e1_fk_adc_lab_case_id`：`FOREIGN KEY (case_id) REFERENCES adc_lab_case(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_lab_event_pkey`：`PRIMARY KEY (id)`。
- `adc_lab_event_review_id_de4c1e40_fk_adc_lab_review_id`：`FOREIGN KEY (review_id) REFERENCES adc_lab_review(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_lab_event_actor_id_2f0d75af`：`CREATE INDEX adc_lab_event_actor_id_2f0d75af ON public.adc_lab_event USING btree (actor_id)`。
- `adc_lab_event_case_id_61c987e1`：`CREATE INDEX adc_lab_event_case_id_61c987e1 ON public.adc_lab_event USING btree (case_id)`。
- `adc_lab_event_operation_id_key`：`CREATE UNIQUE INDEX adc_lab_event_operation_id_key ON public.adc_lab_event USING btree (operation_id)`。
- `adc_lab_event_pkey`：`CREATE UNIQUE INDEX adc_lab_event_pkey ON public.adc_lab_event USING btree (id)`。
- `adc_lab_event_review_id_de4c1e40`：`CREATE INDEX adc_lab_event_review_id_de4c1e40 ON public.adc_lab_event USING btree (review_id)`。

跨表及历史触发器：

- `lab_event_retained`：`CREATE TRIGGER lab_event_retained BEFORE DELETE OR UPDATE ON public.adc_lab_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_lab_review

模型：`clinical.LabReview`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| case_id | bigint | FK | 否 | `adc_lab_case.id` |
| target_step_version_id | bigint | FK | 否 | `adc_plan_step_version.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| reviewer_id | bigint | FK | 否 | `adc_user.id` |
| cycle | integer | — | 否 | — |
| decision | character varying(16) | — | 否 | — |
| findings | character varying(3000) | — | 否 | — |
| coordination_note | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| assessed_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_lab_review_case_id_d23321dd_fk_adc_lab_case_id`：`FOREIGN KEY (case_id) REFERENCES adc_lab_case(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_review_cycle_check`：`CHECK ((cycle >= 0))`。
- `adc_lab_review_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_lab_review_pkey`：`PRIMARY KEY (id)`。
- `adc_lab_review_reviewer_id_2652286d_fk_adc_user_id`：`FOREIGN KEY (reviewer_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_review_source_record_id_66617fd9_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_lab_review_target_step_version__ee0f4abb_fk_adc_plan_`：`FOREIGN KEY (target_step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `lab_review_decision_valid`：`CHECK (((decision)::text = ANY ((ARRAY['ACCEPTED'::character varying, 'REWORK'::character varying])::text[])))`。
- `lab_review_not_future`：`CHECK ((assessed_at <= recorded_at))`。
- `lab_review_real_dispatch_cycle`：`CHECK ((cycle >= 1))`。

索引（含条件唯一索引）：

- `adc_lab_review_case_id_d23321dd`：`CREATE INDEX adc_lab_review_case_id_d23321dd ON public.adc_lab_review USING btree (case_id)`。
- `adc_lab_review_operation_id_key`：`CREATE UNIQUE INDEX adc_lab_review_operation_id_key ON public.adc_lab_review USING btree (operation_id)`。
- `adc_lab_review_pkey`：`CREATE UNIQUE INDEX adc_lab_review_pkey ON public.adc_lab_review USING btree (id)`。
- `adc_lab_review_reviewer_id_2652286d`：`CREATE INDEX adc_lab_review_reviewer_id_2652286d ON public.adc_lab_review USING btree (reviewer_id)`。
- `adc_lab_review_source_record_id_66617fd9`：`CREATE INDEX adc_lab_review_source_record_id_66617fd9 ON public.adc_lab_review USING btree (source_record_id)`。
- `adc_lab_review_target_step_version_id_ee0f4abb`：`CREATE INDEX adc_lab_review_target_step_version_id_ee0f4abb ON public.adc_lab_review USING btree (target_step_version_id)`。

跨表及历史触发器：

- `lab_review_retained`：`CREATE TRIGGER lab_review_retained BEFORE DELETE OR UPDATE ON public.adc_lab_review FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_local_identity_code

模型：`accounts.LocalIdentityCode`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| purpose | character varying(8) | — | 否 | — |
| digest | character varying(64) | UK | 否 | — |
| identity_id | bigint | FK | 是 | `adc_external_identity.id` |
| user_id | bigint | FK | 是 | `adc_user.id` |
| phone | character varying(32) | — | 否 | — |
| expires_at | timestamp with time zone | — | 否 | — |
| consumed_at | timestamp with time zone | — | 是 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_local_identity_c_identity_id_aeeca682_fk_adc_exter`：`FOREIGN KEY (identity_id) REFERENCES adc_external_identity(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_local_identity_code_digest_key`：`UNIQUE (digest)`。
- `adc_local_identity_code_pkey`：`PRIMARY KEY (id)`。
- `adc_local_identity_code_user_id_e82994c4_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `local_identity_code_purpose`：`CHECK ((((identity_id IS NOT NULL) AND ((phone)::text = ''::text) AND ((purpose)::text = 'LOGIN'::text) AND (user_id IS NULL)) OR ((identity_id IS NULL) AND ((purpose)::text = 'PHONE'::text) AND (user_id IS NOT NULL) AND (NOT ((phone)::text = ''::text)))))`。

索引（含条件唯一索引）：

- `adc_local_identity_code_digest_c6ee09e4_like`：`CREATE INDEX adc_local_identity_code_digest_c6ee09e4_like ON public.adc_local_identity_code USING btree (digest varchar_pattern_ops)`。
- `adc_local_identity_code_digest_key`：`CREATE UNIQUE INDEX adc_local_identity_code_digest_key ON public.adc_local_identity_code USING btree (digest)`。
- `adc_local_identity_code_identity_id_aeeca682`：`CREATE INDEX adc_local_identity_code_identity_id_aeeca682 ON public.adc_local_identity_code USING btree (identity_id)`。
- `adc_local_identity_code_pkey`：`CREATE UNIQUE INDEX adc_local_identity_code_pkey ON public.adc_local_identity_code USING btree (id)`。
- `adc_local_identity_code_user_id_e82994c4`：`CREATE INDEX adc_local_identity_code_user_id_e82994c4 ON public.adc_local_identity_code USING btree (user_id)`。

跨表及历史触发器：


## adc_maintenance_action

模型：`equipment.MaintenanceAction`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| order_id | bigint | FK | 否 | `adc_maintenance_order.id` |
| operation_id | uuid | UK | 否 | — |
| sequence | integer | — | 否 | — |
| action | character varying(10) | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_maintenance_acti_order_id_01035220_fk_adc_maint`：`FOREIGN KEY (order_id) REFERENCES adc_maintenance_order(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_action_actor_id_641ebba0_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_action_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_maintenance_action_pkey`：`PRIMARY KEY (id)`。
- `adc_maintenance_action_sequence_check`：`CHECK ((sequence >= 0))`。
- `maintenance_action_sequence`：`UNIQUE (order_id, sequence)`。
- `maintenance_action_valid`：`CHECK (((action)::text = ANY ((ARRAY['OPEN'::character varying, 'START'::character varying, 'ASSIGN'::character varying, 'SUBMIT'::character varying, 'RETURN'::character varying, 'WITHDRAW'::character varying, 'APPROVE'::character varying, 'CANCEL'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_maintenance_action_actor_id_641ebba0`：`CREATE INDEX adc_maintenance_action_actor_id_641ebba0 ON public.adc_maintenance_action USING btree (actor_id)`。
- `adc_maintenance_action_operation_id_key`：`CREATE UNIQUE INDEX adc_maintenance_action_operation_id_key ON public.adc_maintenance_action USING btree (operation_id)`。
- `adc_maintenance_action_order_id_01035220`：`CREATE INDEX adc_maintenance_action_order_id_01035220 ON public.adc_maintenance_action USING btree (order_id)`。
- `adc_maintenance_action_pkey`：`CREATE UNIQUE INDEX adc_maintenance_action_pkey ON public.adc_maintenance_action USING btree (id)`。
- `maintenance_action_sequence`：`CREATE UNIQUE INDEX maintenance_action_sequence ON public.adc_maintenance_action USING btree (order_id, sequence)`。

跨表及历史触发器：

- `maintenance_action_history`：`CREATE TRIGGER maintenance_action_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_maintenance_action FOR EACH ROW EXECUTE FUNCTION adc_maintenance_action_guard()`。

## adc_maintenance_order

模型：`equipment.MaintenanceOrder`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| asset_id | bigint | FK | 否 | `adc_equipment_asset.id` |
| maintenance_event_id | bigint | FK | 否 | `adc_equipment_event.id` |
| issue | character varying(500) | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| assigned_to_id | bigint | FK | 否 | `adc_user.id` |
| due_on | date | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| lock_version | integer | — | 否 | — |
| performed_on | date | — | 是 | — |
| cost | numeric(16,2) | — | 是 | — |
| next_service_due | date | — | 是 | — |
| completion_note | character varying(500) | — | 否 | — |
| schedule_checked | boolean | — | 否 | — |
| submitted_by_id | bigint | FK | 是 | `adc_user.id` |
| submitted_at | timestamp with time zone | — | 是 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| service_event_id | bigint | UK / FK | 是 | `adc_equipment_event.id` |

数据库约束：

- `adc_maintenance_orde_asset_id_74a576ac_fk_adc_equip`：`FOREIGN KEY (asset_id) REFERENCES adc_equipment_asset(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_orde_maintenance_event_id_1167ee28_fk_adc_equip`：`FOREIGN KEY (maintenance_event_id) REFERENCES adc_equipment_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_orde_service_event_id_37fa4024_fk_adc_equip`：`FOREIGN KEY (service_event_id) REFERENCES adc_equipment_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_order_assigned_to_id_9ba5934b_fk_adc_user_id`：`FOREIGN KEY (assigned_to_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_order_created_by_id_1cd457b4_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_order_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_maintenance_order_pkey`：`PRIMARY KEY (id)`。
- `adc_maintenance_order_reviewed_by_id_d081b891_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_maintenance_order_service_event_id_key`：`UNIQUE (service_event_id)`。
- `adc_maintenance_order_submitted_by_id_6bbb8e49_fk_adc_user_id`：`FOREIGN KEY (submitted_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `maintenance_cost_valid`：`CHECK (((cost IS NULL) OR (cost >= (0)::numeric)))`。
- `maintenance_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `maintenance_report_metadata`：`CHECK (((((completion_note)::text = ''::text) AND (cost IS NULL) AND (next_service_due IS NULL) AND (performed_on IS NULL) AND ((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND (NOT schedule_checked) AND (service_event_id IS NULL) AND ((state)::text = ANY ((ARRAY['ASSIGNED'::character varying, 'IN_PROGRESS'::character varying, 'CANCELLED'::character varying])::text[])) AND (submitted_at IS NULL) AND (submitted_by_id IS NULL)) OR ((performed_on IS NOT NULL) AND schedule_checked AND ((state)::text = ANY ((ARRAY['READY'::character varying, 'CLOSED'::character varying])::text[])) AND (submitted_at IS NOT NULL) AND (submitted_by_id = assigned_to_id) AND (submitted_by_id IS NOT NULL) AND (NOT ((completion_note)::text = ''::text)) AND ((((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND (service_event_id IS NULL) AND ((state)::text = 'READY'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND (service_event_id IS NOT NULL) AND ((state)::text = 'CLOSED'::text) AND (NOT ((review_reason)::text = ''::text)))))))`。
- `maintenance_separate_review`：`CHECK (((reviewed_by_id IS NULL) OR ((NOT ((reviewed_by_id = submitted_by_id) AND (reviewed_by_id IS NOT NULL) AND (submitted_by_id IS NOT NULL))) AND (NOT ((reviewed_by_id = assigned_to_id) AND (reviewed_by_id IS NOT NULL))))))`。
- `maintenance_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['ASSIGNED'::character varying, 'IN_PROGRESS'::character varying, 'READY'::character varying, 'CLOSED'::character varying, 'CANCELLED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_maintenance_order_asset_id_74a576ac`：`CREATE INDEX adc_maintenance_order_asset_id_74a576ac ON public.adc_maintenance_order USING btree (asset_id)`。
- `adc_maintenance_order_assigned_to_id_9ba5934b`：`CREATE INDEX adc_maintenance_order_assigned_to_id_9ba5934b ON public.adc_maintenance_order USING btree (assigned_to_id)`。
- `adc_maintenance_order_created_by_id_1cd457b4`：`CREATE INDEX adc_maintenance_order_created_by_id_1cd457b4 ON public.adc_maintenance_order USING btree (created_by_id)`。
- `adc_maintenance_order_maintenance_event_id_1167ee28`：`CREATE INDEX adc_maintenance_order_maintenance_event_id_1167ee28 ON public.adc_maintenance_order USING btree (maintenance_event_id)`。
- `adc_maintenance_order_pkey`：`CREATE UNIQUE INDEX adc_maintenance_order_pkey ON public.adc_maintenance_order USING btree (id)`。
- `adc_maintenance_order_reviewed_by_id_d081b891`：`CREATE INDEX adc_maintenance_order_reviewed_by_id_d081b891 ON public.adc_maintenance_order USING btree (reviewed_by_id)`。
- `adc_maintenance_order_service_event_id_key`：`CREATE UNIQUE INDEX adc_maintenance_order_service_event_id_key ON public.adc_maintenance_order USING btree (service_event_id)`。
- `adc_maintenance_order_submitted_by_id_6bbb8e49`：`CREATE INDEX adc_maintenance_order_submitted_by_id_6bbb8e49 ON public.adc_maintenance_order USING btree (submitted_by_id)`。
- `maintenance_one_active`：`CREATE UNIQUE INDEX maintenance_one_active ON public.adc_maintenance_order USING btree (asset_id) WHERE ((state)::text = ANY ((ARRAY['ASSIGNED'::character varying, 'IN_PROGRESS'::character varying, 'READY'::character varying])::text[]))`。
- `maintenance_queue_idx`：`CREATE INDEX maintenance_queue_idx ON public.adc_maintenance_order USING btree (state, due_on)`。

跨表及历史触发器：

- `maintenance_final_consistency`：`CREATE CONSTRAINT TRIGGER maintenance_final_consistency AFTER INSERT OR UPDATE ON public.adc_maintenance_order DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_maintenance_final_guard()`。
- `maintenance_order_history`：`CREATE TRIGGER maintenance_order_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_maintenance_order FOR EACH ROW EXECUTE FUNCTION adc_maintenance_order_guard()`。

## adc_management_action

模型：`finance.ManagementAction`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| period_id | bigint | FK | 否 | `adc_cost_month.id` |
| cost_id | bigint | FK | 是 | `adc_monthly_cost.id` |
| report_id | bigint | FK | 是 | `adc_management_report.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| action | character varying(16) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_management_actio_report_id_9e328ca7_fk_adc_manag`：`FOREIGN KEY (report_id) REFERENCES adc_management_report(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_management_action_actor_id_9951c76d_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_management_action_cost_id_3ed36afd_fk_adc_monthly_cost_id`：`FOREIGN KEY (cost_id) REFERENCES adc_monthly_cost(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_management_action_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_management_action_period_id_7df65535_fk_adc_cost_month_id`：`FOREIGN KEY (period_id) REFERENCES adc_cost_month(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_management_action_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_management_action_actor_id_9951c76d`：`CREATE INDEX adc_management_action_actor_id_9951c76d ON public.adc_management_action USING btree (actor_id)`。
- `adc_management_action_cost_id_3ed36afd`：`CREATE INDEX adc_management_action_cost_id_3ed36afd ON public.adc_management_action USING btree (cost_id)`。
- `adc_management_action_operation_id_key`：`CREATE UNIQUE INDEX adc_management_action_operation_id_key ON public.adc_management_action USING btree (operation_id)`。
- `adc_management_action_period_id_7df65535`：`CREATE INDEX adc_management_action_period_id_7df65535 ON public.adc_management_action USING btree (period_id)`。
- `adc_management_action_pkey`：`CREATE UNIQUE INDEX adc_management_action_pkey ON public.adc_management_action USING btree (id)`。
- `adc_management_action_report_id_9e328ca7`：`CREATE INDEX adc_management_action_report_id_9e328ca7 ON public.adc_management_action USING btree (report_id)`。

跨表及历史触发器：

- `management_action_history`：`CREATE TRIGGER management_action_history BEFORE DELETE OR UPDATE ON public.adc_management_action FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_management_report

模型：`finance.ManagementReport`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| period_id | bigint | FK | 否 | `adc_cost_month.id` |
| sequence | integer | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| digest | character varying(64) | — | 否 | — |
| confirmed_by_id | bigint | FK | 否 | `adc_user.id` |
| confirmed_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_management_report_confirmed_by_id_888039ce_fk_adc_user_id`：`FOREIGN KEY (confirmed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_management_report_period_id_c6af5b17_fk_adc_cost_month_id`：`FOREIGN KEY (period_id) REFERENCES adc_cost_month(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_management_report_pkey`：`PRIMARY KEY (id)`。
- `adc_management_report_sequence_check`：`CHECK ((sequence >= 0))`。
- `management_report_sequence`：`UNIQUE (period_id, sequence)`。

索引（含条件唯一索引）：

- `adc_management_report_confirmed_by_id_888039ce`：`CREATE INDEX adc_management_report_confirmed_by_id_888039ce ON public.adc_management_report USING btree (confirmed_by_id)`。
- `adc_management_report_period_id_c6af5b17`：`CREATE INDEX adc_management_report_period_id_c6af5b17 ON public.adc_management_report USING btree (period_id)`。
- `adc_management_report_pkey`：`CREATE UNIQUE INDEX adc_management_report_pkey ON public.adc_management_report USING btree (id)`。
- `management_report_sequence`：`CREATE UNIQUE INDEX management_report_sequence ON public.adc_management_report USING btree (period_id, sequence)`。

跨表及历史触发器：

- `management_report_history`：`CREATE TRIGGER management_report_history BEFORE DELETE OR UPDATE ON public.adc_management_report FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_medical_consent

模型：`clinical.MedicalConsent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| step_id | bigint | UK / FK | 否 | `adc_treatment_step.id` |
| revision | integer | — | 否 | — |
| opened_by_id | bigint | FK | 否 | `adc_user.id` |
| opened_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_medical_consent_opened_by_id_75beec21_fk_adc_user_id`：`FOREIGN KEY (opened_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_consent_pkey`：`PRIMARY KEY (id)`。
- `adc_medical_consent_revision_check`：`CHECK ((revision >= 0))`。
- `adc_medical_consent_step_id_2f07ac1f_fk_adc_treatment_step_id`：`FOREIGN KEY (step_id) REFERENCES adc_treatment_step(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_consent_step_id_key`：`UNIQUE (step_id)`。

索引（含条件唯一索引）：

- `adc_medical_consent_opened_by_id_75beec21`：`CREATE INDEX adc_medical_consent_opened_by_id_75beec21 ON public.adc_medical_consent USING btree (opened_by_id)`。
- `adc_medical_consent_pkey`：`CREATE UNIQUE INDEX adc_medical_consent_pkey ON public.adc_medical_consent USING btree (id)`。
- `adc_medical_consent_step_id_key`：`CREATE UNIQUE INDEX adc_medical_consent_step_id_key ON public.adc_medical_consent USING btree (step_id)`。

跨表及历史触发器：

- `consent_identity_retained`：`CREATE TRIGGER consent_identity_retained BEFORE DELETE OR UPDATE ON public.adc_medical_consent FOR EACH ROW EXECUTE FUNCTION adc_consent_identity_guard()`。

## adc_medical_proxy

模型：`portal.MedicalProxy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| delegate_id | bigint | FK | 否 | `adc_user.id` |
| kind | character varying(16) | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_medical_proxy_clinic_id_26da2f99_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_created_by_id_d0bc8665_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_delegate_id_af481a42_fk_adc_user_id`：`FOREIGN KEY (delegate_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_patient_id_87d421fc_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_pkey`：`PRIMARY KEY (id)`。
- `adc_medical_proxy_revision_check`：`CHECK ((revision >= 0))`。
- `medical_proxy_kind`：`CHECK (((kind)::text = ANY ((ARRAY['GUARDIAN'::character varying, 'WRITTEN'::character varying])::text[])))`。
- `medical_proxy_state`：`CHECK (((state)::text = ANY ((ARRAY['MATERIALS'::character varying, 'DOCTOR'::character varying, 'REVIEW'::character varying, 'ACTIVE'::character varying, 'RETURNED'::character varying, 'REJECTED'::character varying, 'SUSPENDED'::character varying, 'REVOKED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_medical_proxy_clinic_id_26da2f99`：`CREATE INDEX adc_medical_proxy_clinic_id_26da2f99 ON public.adc_medical_proxy USING btree (clinic_id)`。
- `adc_medical_proxy_created_by_id_d0bc8665`：`CREATE INDEX adc_medical_proxy_created_by_id_d0bc8665 ON public.adc_medical_proxy USING btree (created_by_id)`。
- `adc_medical_proxy_delegate_id_af481a42`：`CREATE INDEX adc_medical_proxy_delegate_id_af481a42 ON public.adc_medical_proxy USING btree (delegate_id)`。
- `adc_medical_proxy_patient_id_87d421fc`：`CREATE INDEX adc_medical_proxy_patient_id_87d421fc ON public.adc_medical_proxy USING btree (patient_id)`。
- `adc_medical_proxy_pkey`：`CREATE UNIQUE INDEX adc_medical_proxy_pkey ON public.adc_medical_proxy USING btree (id)`。
- `medical_proxy_queue`：`CREATE INDEX medical_proxy_queue ON public.adc_medical_proxy USING btree (clinic_id, state)`。

跨表及历史触发器：

- `medical_proxy_head_retained`：`CREATE TRIGGER medical_proxy_head_retained BEFORE DELETE OR UPDATE ON public.adc_medical_proxy FOR EACH ROW EXECUTE FUNCTION adc_medical_proxy_head_guard()`。

## adc_medical_proxy_event

模型：`portal.MedicalProxyEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| proxy_id | bigint | FK | 否 | `adc_medical_proxy.id` |
| version_id | bigint | FK | 否 | `adc_medical_proxy_version.id` |
| sequence | integer | — | 否 | — |
| action | character varying(20) | — | 否 | — |
| resulting_state | character varying(16) | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| reviewer_id | bigint | FK | 是 | `adc_clinical_reviewer.id` |
| note | character varying(1000) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_medical_proxy_ev_proxy_id_77226393_fk_adc_medic`：`FOREIGN KEY (proxy_id) REFERENCES adc_medical_proxy(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_ev_reviewer_id_47139c6c_fk_adc_clini`：`FOREIGN KEY (reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_ev_version_id_a838a8d1_fk_adc_medic`：`FOREIGN KEY (version_id) REFERENCES adc_medical_proxy_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_event_actor_id_56a6dbbc_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_medical_proxy_event_pkey`：`PRIMARY KEY (id)`。
- `adc_medical_proxy_event_sequence_check`：`CHECK ((sequence >= 0))`。
- `medical_proxy_event_order`：`UNIQUE (proxy_id, sequence)`。

索引（含条件唯一索引）：

- `adc_medical_proxy_event_actor_id_56a6dbbc`：`CREATE INDEX adc_medical_proxy_event_actor_id_56a6dbbc ON public.adc_medical_proxy_event USING btree (actor_id)`。
- `adc_medical_proxy_event_operation_id_key`：`CREATE UNIQUE INDEX adc_medical_proxy_event_operation_id_key ON public.adc_medical_proxy_event USING btree (operation_id)`。
- `adc_medical_proxy_event_pkey`：`CREATE UNIQUE INDEX adc_medical_proxy_event_pkey ON public.adc_medical_proxy_event USING btree (id)`。
- `adc_medical_proxy_event_proxy_id_77226393`：`CREATE INDEX adc_medical_proxy_event_proxy_id_77226393 ON public.adc_medical_proxy_event USING btree (proxy_id)`。
- `adc_medical_proxy_event_reviewer_id_47139c6c`：`CREATE INDEX adc_medical_proxy_event_reviewer_id_47139c6c ON public.adc_medical_proxy_event USING btree (reviewer_id)`。
- `adc_medical_proxy_event_version_id_a838a8d1`：`CREATE INDEX adc_medical_proxy_event_version_id_a838a8d1 ON public.adc_medical_proxy_event USING btree (version_id)`。
- `medical_proxy_event_order`：`CREATE UNIQUE INDEX medical_proxy_event_order ON public.adc_medical_proxy_event USING btree (proxy_id, sequence)`。

跨表及历史触发器：

- `medical_proxy_event_retained`：`CREATE TRIGGER medical_proxy_event_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_medical_proxy_event FOR EACH ROW EXECUTE FUNCTION adc_medical_proxy_event_guard()`。

## adc_medical_proxy_scope

模型：`portal.MedicalProxyScope`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| version_id | bigint | FK | 否 | `adc_medical_proxy_version.id` |
| step_id | bigint | FK | 否 | `adc_treatment_step.id` |

数据库约束：

- `adc_medical_proxy_sc_step_id_d4de7115_fk_adc_treat`：`FOREIGN KEY (step_id) REFERENCES adc_treatment_step(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_sc_version_id_5ad5158a_fk_adc_medic`：`FOREIGN KEY (version_id) REFERENCES adc_medical_proxy_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_scope_pkey`：`PRIMARY KEY (id)`。
- `medical_proxy_step_scope`：`UNIQUE (version_id, step_id)`。

索引（含条件唯一索引）：

- `adc_medical_proxy_scope_pkey`：`CREATE UNIQUE INDEX adc_medical_proxy_scope_pkey ON public.adc_medical_proxy_scope USING btree (id)`。
- `adc_medical_proxy_scope_step_id_d4de7115`：`CREATE INDEX adc_medical_proxy_scope_step_id_d4de7115 ON public.adc_medical_proxy_scope USING btree (step_id)`。
- `adc_medical_proxy_scope_version_id_5ad5158a`：`CREATE INDEX adc_medical_proxy_scope_version_id_5ad5158a ON public.adc_medical_proxy_scope USING btree (version_id)`。
- `medical_proxy_step_scope`：`CREATE UNIQUE INDEX medical_proxy_step_scope ON public.adc_medical_proxy_scope USING btree (version_id, step_id)`。

跨表及历史触发器：

- `medical_proxy_scope_retained`：`CREATE TRIGGER medical_proxy_scope_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_medical_proxy_scope FOR EACH ROW EXECUTE FUNCTION adc_medical_proxy_scope_guard()`。

## adc_medical_proxy_version

模型：`portal.MedicalProxyVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_snapshot | jsonb | — | 否 | — |
| delegate_name | character varying(100) | — | 否 | — |
| proxy_id | bigint | FK | 否 | `adc_medical_proxy.id` |
| number | integer | — | 否 | — |
| plan_id | bigint | FK | 否 | `adc_treatment_plan.id` |
| identity_reference | character varying(500) | — | 否 | — |
| authority_reference | character varying(500) | — | 否 | — |
| applicability | character varying(1000) | — | 否 | — |
| valid_from | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| submitted_by_id | bigint | FK | 否 | `adc_user.id` |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_medical_proxy_ve_plan_id_ce2212d6_fk_adc_treat`：`FOREIGN KEY (plan_id) REFERENCES adc_treatment_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_ve_proxy_id_37dc6124_fk_adc_medic`：`FOREIGN KEY (proxy_id) REFERENCES adc_medical_proxy(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_ve_submitted_by_id_c720623a_fk_adc_user_`：`FOREIGN KEY (submitted_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medical_proxy_version_number_check`：`CHECK ((number >= 0))`。
- `adc_medical_proxy_version_pkey`：`PRIMARY KEY (id)`。
- `medical_proxy_interval`：`CHECK ((valid_until > valid_from))`。
- `medical_proxy_version_number`：`UNIQUE (proxy_id, number)`。

索引（含条件唯一索引）：

- `adc_medical_proxy_version_pkey`：`CREATE UNIQUE INDEX adc_medical_proxy_version_pkey ON public.adc_medical_proxy_version USING btree (id)`。
- `adc_medical_proxy_version_plan_id_ce2212d6`：`CREATE INDEX adc_medical_proxy_version_plan_id_ce2212d6 ON public.adc_medical_proxy_version USING btree (plan_id)`。
- `adc_medical_proxy_version_proxy_id_37dc6124`：`CREATE INDEX adc_medical_proxy_version_proxy_id_37dc6124 ON public.adc_medical_proxy_version USING btree (proxy_id)`。
- `adc_medical_proxy_version_submitted_by_id_c720623a`：`CREATE INDEX adc_medical_proxy_version_submitted_by_id_c720623a ON public.adc_medical_proxy_version USING btree (submitted_by_id)`。
- `medical_proxy_version_number`：`CREATE UNIQUE INDEX medical_proxy_version_number ON public.adc_medical_proxy_version USING btree (proxy_id, number)`。

跨表及历史触发器：

- `medical_proxy_version_retained`：`CREATE TRIGGER medical_proxy_version_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_medical_proxy_version FOR EACH ROW EXECUTE FUNCTION adc_medical_proxy_version_guard()`。

## adc_medication_charge

模型：`care.MedicationCharge`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| record_version_id | bigint | FK | 否 | `adc_visit_record_version.id` |
| quote_line_id | bigint | FK | 否 | `adc_pharmacy_quote_line.id` |
| through_movement_id | bigint | FK | 否 | `adc_dispense_movement.id` |
| quantity | integer | — | 否 | — |
| line_amount | numeric(16,2) | — | 否 | — |

数据库约束：

- `adc_medication_charg_quote_line_id_b759ef09_fk_adc_pharm`：`FOREIGN KEY (quote_line_id) REFERENCES adc_pharmacy_quote_line(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medication_charg_record_version_id_b676a54c_fk_adc_visit`：`FOREIGN KEY (record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medication_charg_through_movement_id_ece1514e_fk_adc_dispe`：`FOREIGN KEY (through_movement_id) REFERENCES adc_dispense_movement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_medication_charge_pkey`：`PRIMARY KEY (id)`。
- `adc_medication_charge_quantity_check`：`CHECK ((quantity >= 0))`。
- `medication_charge_item_unique`：`UNIQUE (record_version_id, quote_line_id)`。
- `medication_charge_values`：`CHECK (((line_amount >= (0)::numeric) AND (quantity >= 0) AND (quantity <= 9999)))`。

索引（含条件唯一索引）：

- `adc_medication_charge_pkey`：`CREATE UNIQUE INDEX adc_medication_charge_pkey ON public.adc_medication_charge USING btree (id)`。
- `adc_medication_charge_quote_line_id_b759ef09`：`CREATE INDEX adc_medication_charge_quote_line_id_b759ef09 ON public.adc_medication_charge USING btree (quote_line_id)`。
- `adc_medication_charge_record_version_id_b676a54c`：`CREATE INDEX adc_medication_charge_record_version_id_b676a54c ON public.adc_medication_charge USING btree (record_version_id)`。
- `adc_medication_charge_through_movement_id_ece1514e`：`CREATE INDEX adc_medication_charge_through_movement_id_ece1514e ON public.adc_medication_charge USING btree (through_movement_id)`。
- `medication_charge_item_unique`：`CREATE UNIQUE INDEX medication_charge_item_unique ON public.adc_medication_charge USING btree (record_version_id, quote_line_id)`。

跨表及历史触发器：

- `medication_charge_published_guard`：`CREATE TRIGGER medication_charge_published_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_medication_charge FOR EACH ROW EXECUTE FUNCTION adc_protect_published_line()`。
- `medication_charge_source`：`CREATE TRIGGER medication_charge_source BEFORE INSERT OR UPDATE ON public.adc_medication_charge FOR EACH ROW EXECUTE FUNCTION adc_guard_medication_charge()`。

## adc_mfa_recovery_code

模型：`accounts.MfaRecoveryCode`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| credential_id | bigint | FK | 否 | `adc_totp_credential.id` |
| salted_hash | character varying(97) | — | 否 | — |
| used_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_mfa_recovery_cod_credential_id_51730089_fk_adc_totp_`：`FOREIGN KEY (credential_id) REFERENCES adc_totp_credential(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_mfa_recovery_code_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_mfa_recovery_code_pkey`：`CREATE UNIQUE INDEX adc_mfa_recovery_code_pkey ON public.adc_mfa_recovery_code USING btree (id)`。

跨表及历史触发器：


## adc_monthly_cost

模型：`finance.MonthlyCost`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| period_id | bigint | FK | 否 | `adc_cost_month.id` |
| dentist_id | bigint | FK | 是 | `adc_dentist.id` |
| category | character varying(16) | — | 否 | — |
| amount | numeric(16,2) | — | 否 | — |
| reference | character varying(160) | — | 否 | — |
| basis | character varying(500) | — | 否 | — |
| equipment_event_id | bigint | FK | 是 | `adc_equipment_event.id` |
| replaces_id | bigint | FK | 是 | `adc_monthly_cost.id` |
| state | character varying(12) | — | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_note | character varying(500) | — | 否 | — |

数据库约束：

- `adc_monthly_cost_dentist_id_5d7c80c0_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_monthly_cost_equipment_event_id_97c0b3a3_fk_adc_equip`：`FOREIGN KEY (equipment_event_id) REFERENCES adc_equipment_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_monthly_cost_period_id_7f47c420_fk_adc_cost_month_id`：`FOREIGN KEY (period_id) REFERENCES adc_cost_month(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_monthly_cost_pkey`：`PRIMARY KEY (id)`。
- `adc_monthly_cost_prepared_by_id_34091f54_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_monthly_cost_replaces_id_6fed1645_fk_adc_monthly_cost_id`：`FOREIGN KEY (replaces_id) REFERENCES adc_monthly_cost(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_monthly_cost_reviewed_by_id_efc21320_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `monthly_cost_independent`：`CHECK ((NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL))))`。
- `monthly_cost_nonnegative`：`CHECK ((amount >= (0)::numeric))`。
- `monthly_cost_review_metadata`：`CHECK ((((reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['APPROVED'::character varying, 'REJECTED'::character varying])::text[])))))`。
- `monthly_cost_state`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_monthly_cost_dentist_id_5d7c80c0`：`CREATE INDEX adc_monthly_cost_dentist_id_5d7c80c0 ON public.adc_monthly_cost USING btree (dentist_id)`。
- `adc_monthly_cost_equipment_event_id_97c0b3a3`：`CREATE INDEX adc_monthly_cost_equipment_event_id_97c0b3a3 ON public.adc_monthly_cost USING btree (equipment_event_id)`。
- `adc_monthly_cost_period_id_7f47c420`：`CREATE INDEX adc_monthly_cost_period_id_7f47c420 ON public.adc_monthly_cost USING btree (period_id)`。
- `adc_monthly_cost_pkey`：`CREATE UNIQUE INDEX adc_monthly_cost_pkey ON public.adc_monthly_cost USING btree (id)`。
- `adc_monthly_cost_prepared_by_id_34091f54`：`CREATE INDEX adc_monthly_cost_prepared_by_id_34091f54 ON public.adc_monthly_cost USING btree (prepared_by_id)`。
- `adc_monthly_cost_replaces_id_6fed1645`：`CREATE INDEX adc_monthly_cost_replaces_id_6fed1645 ON public.adc_monthly_cost USING btree (replaces_id)`。
- `adc_monthly_cost_reviewed_by_id_efc21320`：`CREATE INDEX adc_monthly_cost_reviewed_by_id_efc21320 ON public.adc_monthly_cost USING btree (reviewed_by_id)`。
- `monthly_cost_live_correction`：`CREATE UNIQUE INDEX monthly_cost_live_correction ON public.adc_monthly_cost USING btree (replaces_id) WHERE ((replaces_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying])::text[])))`。
- `monthly_cost_source_unique`：`CREATE UNIQUE INDEX monthly_cost_source_unique ON public.adc_monthly_cost USING btree (period_id, reference) WHERE ((replaces_id IS NULL) AND ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying])::text[])))`。
- `monthly_equipment_cost_once`：`CREATE UNIQUE INDEX monthly_equipment_cost_once ON public.adc_monthly_cost USING btree (equipment_event_id) WHERE ((equipment_event_id IS NOT NULL) AND (replaces_id IS NULL) AND ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying])::text[])))`。

跨表及历史触发器：

- `monthly_cost_history`：`CREATE TRIGGER monthly_cost_history BEFORE DELETE OR UPDATE ON public.adc_monthly_cost FOR EACH ROW EXECUTE FUNCTION adc_monthly_cost_history()`。

## adc_next_visit_instruction

模型：`clinical.NextVisitInstruction`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| step_version_id | bigint | FK | 是 | `adc_plan_step_version.id` |
| service_id | bigint | FK | 否 | `adc_booking_service.id` |
| earliest_on | date | — | 否 | — |
| latest_on | date | — | 否 | — |
| clinical_purpose | character varying(1000) | — | 否 | — |
| booking_note | character varying(500) | — | 否 | — |
| completion_rule | character varying(24) | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_next_visit_instr_recorded_by_id_f5ae630d_fk_adc_user_`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_next_visit_instr_service_id_f822e30b_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_next_visit_instr_source_record_id_37f395e4_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_next_visit_instr_step_version_id_ceae4ff4_fk_adc_plan_`：`FOREIGN KEY (step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_next_visit_instruction_pkey`：`PRIMARY KEY (id)`。
- `adc_next_visit_instruction_revision_check`：`CHECK ((revision >= 0))`。
- `next_visit_completion_rule_valid`：`CHECK ((((completion_rule)::text = ANY ((ARRAY['UNSPECIFIED'::character varying, 'EXAM_CONFIRMED'::character varying])::text[])) OR (((completion_rule)::text = 'STEP_COMPLETED'::text) AND (step_version_id IS NOT NULL))))`。
- `next_visit_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['OPEN'::character varying, 'WITHDRAWN'::character varying])::text[])))`。
- `next_visit_window_valid`：`CHECK ((earliest_on <= latest_on))`。

索引（含条件唯一索引）：

- `adc_next_visit_instruction_pkey`：`CREATE UNIQUE INDEX adc_next_visit_instruction_pkey ON public.adc_next_visit_instruction USING btree (id)`。
- `adc_next_visit_instruction_recorded_by_id_f5ae630d`：`CREATE INDEX adc_next_visit_instruction_recorded_by_id_f5ae630d ON public.adc_next_visit_instruction USING btree (recorded_by_id)`。
- `adc_next_visit_instruction_service_id_f822e30b`：`CREATE INDEX adc_next_visit_instruction_service_id_f822e30b ON public.adc_next_visit_instruction USING btree (service_id)`。
- `adc_next_visit_instruction_source_record_id_37f395e4`：`CREATE INDEX adc_next_visit_instruction_source_record_id_37f395e4 ON public.adc_next_visit_instruction USING btree (source_record_id)`。
- `adc_next_visit_instruction_step_version_id_ceae4ff4`：`CREATE INDEX adc_next_visit_instruction_step_version_id_ceae4ff4 ON public.adc_next_visit_instruction USING btree (step_version_id)`。

跨表及历史触发器：

- `next_visit_instruction_retained`：`CREATE TRIGGER next_visit_instruction_retained BEFORE DELETE OR UPDATE ON public.adc_next_visit_instruction FOR EACH ROW EXECUTE FUNCTION adc_next_visit_instruction_guard()`。

## adc_notification_outbox

模型：`notifications.NotificationOutbox`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| source_event_id | bigint | UK / FK | 否 | `adc_audit_event.id` |
| task_id | bigint | FK | 否 | `adc_coordination_task.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| task_revision | bigint | — | 否 | — |
| action | character varying(12) | — | 否 | — |
| event_state | character varying(12) | — | 否 | — |
| occurred_at | timestamp with time zone | — | 否 | — |
| recipients | jsonb | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| attempts | smallint | — | 否 | — |
| retry_round | integer | — | 否 | — |
| next_attempt_at | timestamp with time zone | — | 是 | — |
| completed_at | timestamp with time zone | — | 是 | — |
| delivered_count | integer | — | 否 | — |
| suppressed_count | integer | — | 否 | — |
| error_code | character varying(24) | — | 否 | — |

数据库约束：

- `adc_notification_out_source_event_id_3f6ec0b0_fk_adc_audit`：`FOREIGN KEY (source_event_id) REFERENCES adc_audit_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_notification_out_task_id_fc8830c7_fk_adc_coord`：`FOREIGN KEY (task_id) REFERENCES adc_coordination_task(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_notification_outbox_attempts_check`：`CHECK ((attempts >= 0))`。
- `adc_notification_outbox_clinic_id_00ce60c6_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_notification_outbox_delivered_count_check`：`CHECK ((delivered_count >= 0))`。
- `adc_notification_outbox_pkey`：`PRIMARY KEY (id)`。
- `adc_notification_outbox_retry_round_check`：`CHECK ((retry_round >= 0))`。
- `adc_notification_outbox_source_event_id_key`：`UNIQUE (source_event_id)`。
- `adc_notification_outbox_suppressed_count_check`：`CHECK ((suppressed_count >= 0))`。
- `adc_notification_outbox_task_revision_check`：`CHECK ((task_revision >= 0))`。
- `notice_attempt_limit`：`CHECK ((attempts <= 5))`。
- `notice_delivery_nonzero`：`CHECK (((NOT ((state)::text = 'DELIVERED'::text)) OR (delivered_count > 0)))`。
- `notice_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'DELIVERED'::character varying, 'NO_RECIPIENTS'::character varying, 'FAILED'::character varying])::text[])))`。
- `notice_timing_valid`：`CHECK ((((completed_at IS NULL) AND (next_attempt_at IS NOT NULL) AND ((state)::text = 'PENDING'::text)) OR ((NOT ((state)::text = 'PENDING'::text)) AND (completed_at IS NOT NULL) AND (next_attempt_at IS NULL))))`。

索引（含条件唯一索引）：

- `adc_notification_outbox_clinic_id_00ce60c6`：`CREATE INDEX adc_notification_outbox_clinic_id_00ce60c6 ON public.adc_notification_outbox USING btree (clinic_id)`。
- `adc_notification_outbox_pkey`：`CREATE UNIQUE INDEX adc_notification_outbox_pkey ON public.adc_notification_outbox USING btree (id)`。
- `adc_notification_outbox_source_event_id_key`：`CREATE UNIQUE INDEX adc_notification_outbox_source_event_id_key ON public.adc_notification_outbox USING btree (source_event_id)`。
- `adc_notification_outbox_task_id_fc8830c7`：`CREATE INDEX adc_notification_outbox_task_id_fc8830c7 ON public.adc_notification_outbox USING btree (task_id)`。
- `notice_due_idx`：`CREATE INDEX notice_due_idx ON public.adc_notification_outbox USING btree (state, next_attempt_at, id)`。

跨表及历史触发器：

- `notice_identity_guard`：`CREATE TRIGGER notice_identity_guard BEFORE DELETE OR UPDATE ON public.adc_notification_outbox FOR EACH ROW EXECUTE FUNCTION adc_notice_immutable()`。

## adc_nursing_duty

模型：`supplies.NursingDuty`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| user_id | bigint | FK | 否 | `adc_user.id` |
| kind | character varying(10) | — | 否 | — |
| reference | character varying(120) | — | 否 | — |
| valid_from | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| revoked_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_nursing_duty_clinic_id_20621066_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_nursing_duty_pkey`：`PRIMARY KEY (id)`。
- `adc_nursing_duty_user_id_ca42a3e6_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `nursing_duty_period`：`CHECK ((((kind)::text = ANY ((ARRAY['EXECUTE'::character varying, 'STERILITY'::character varying])::text[])) AND (valid_until > valid_from)))`。

索引（含条件唯一索引）：

- `adc_nursing_duty_clinic_id_20621066`：`CREATE INDEX adc_nursing_duty_clinic_id_20621066 ON public.adc_nursing_duty USING btree (clinic_id)`。
- `adc_nursing_duty_pkey`：`CREATE UNIQUE INDEX adc_nursing_duty_pkey ON public.adc_nursing_duty USING btree (id)`。
- `adc_nursing_duty_user_id_ca42a3e6`：`CREATE INDEX adc_nursing_duty_user_id_ca42a3e6 ON public.adc_nursing_duty USING btree (user_id)`。
- `nursing_duty_active_unique`：`CREATE UNIQUE INDEX nursing_duty_active_unique ON public.adc_nursing_duty USING btree (user_id, clinic_id, kind) WHERE (revoked_at IS NULL)`。

跨表及历史触发器：


## adc_nursing_execution

模型：`supplies.NursingExecution`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| performed_id | bigint | FK | 是 | `adc_performed_procedure.id` |
| sterile_pack_id | bigint | UK / FK | 是 | `adc_sterile_pack.id` |
| issue_id | bigint | FK | 是 | `adc_dispense_movement.id` |
| kind | character varying(10) | — | 否 | — |
| quantity | integer | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_nursing_duty.id` |
| reason | character varying(500) | — | 否 | — |
| observed_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |

数据库约束：

- `adc_nursing_executio_issue_id_d478ff00_fk_adc_dispe`：`FOREIGN KEY (issue_id) REFERENCES adc_dispense_movement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_nursing_executio_performed_id_233e1732_fk_adc_perfo`：`FOREIGN KEY (performed_id) REFERENCES adc_performed_procedure(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_nursing_executio_sterile_pack_id_bccb68d7_fk_adc_steri`：`FOREIGN KEY (sterile_pack_id) REFERENCES adc_sterile_pack(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_nursing_execution_actor_id_dc7b75b1_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_nursing_execution_duty_id_203cc20f_fk_adc_nursing_duty_id`：`FOREIGN KEY (duty_id) REFERENCES adc_nursing_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_nursing_execution_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_nursing_execution_pkey`：`PRIMARY KEY (id)`。
- `adc_nursing_execution_quantity_check`：`CHECK ((quantity >= 0))`。
- `adc_nursing_execution_sterile_pack_id_key`：`UNIQUE (sterile_pack_id)`。
- `adc_nursing_execution_visit_id_92c10279_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `nursing_execution_source`：`CHECK ((((issue_id IS NULL) AND ((kind)::text = 'MATERIAL'::text) AND (performed_id IS NOT NULL) AND (quantity >= 1) AND (sterile_pack_id IS NULL)) OR ((issue_id IS NULL) AND ((kind)::text = 'STERILE'::text) AND (performed_id IS NOT NULL) AND (quantity = 1) AND (sterile_pack_id IS NOT NULL)) OR ((issue_id IS NOT NULL) AND ((kind)::text = 'ADMINISTER'::text) AND (performed_id IS NULL) AND (quantity >= 1) AND (sterile_pack_id IS NULL)) OR ((issue_id IS NULL) AND ((kind)::text = 'ESCALATE'::text) AND (performed_id IS NULL) AND (quantity = 0) AND (sterile_pack_id IS NULL))))`。
- `nursing_execution_time_reason`：`CHECK (((observed_at <= recorded_at) AND (NOT ((reason)::text = ''::text))))`。
- `nursing_stock_required`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_nursing_execution_actor_id_dc7b75b1`：`CREATE INDEX adc_nursing_execution_actor_id_dc7b75b1 ON public.adc_nursing_execution USING btree (actor_id)`。
- `adc_nursing_execution_duty_id_203cc20f`：`CREATE INDEX adc_nursing_execution_duty_id_203cc20f ON public.adc_nursing_execution USING btree (duty_id)`。
- `adc_nursing_execution_issue_id_d478ff00`：`CREATE INDEX adc_nursing_execution_issue_id_d478ff00 ON public.adc_nursing_execution USING btree (issue_id)`。
- `adc_nursing_execution_operation_id_key`：`CREATE UNIQUE INDEX adc_nursing_execution_operation_id_key ON public.adc_nursing_execution USING btree (operation_id)`。
- `adc_nursing_execution_performed_id_233e1732`：`CREATE INDEX adc_nursing_execution_performed_id_233e1732 ON public.adc_nursing_execution USING btree (performed_id)`。
- `adc_nursing_execution_pkey`：`CREATE UNIQUE INDEX adc_nursing_execution_pkey ON public.adc_nursing_execution USING btree (id)`。
- `adc_nursing_execution_sterile_pack_id_key`：`CREATE UNIQUE INDEX adc_nursing_execution_sterile_pack_id_key ON public.adc_nursing_execution USING btree (sterile_pack_id)`。
- `adc_nursing_execution_visit_id_92c10279`：`CREATE INDEX adc_nursing_execution_visit_id_92c10279 ON public.adc_nursing_execution USING btree (visit_id)`。

跨表及历史触发器：

- `nursing_execution_retained`：`CREATE TRIGGER nursing_execution_retained BEFORE DELETE OR UPDATE ON public.adc_nursing_execution FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `nursing_execution_scope`：`CREATE TRIGGER nursing_execution_scope BEFORE INSERT ON public.adc_nursing_execution FOR EACH ROW EXECUTE FUNCTION adc_guard_nursing_execution()`。
- `nursing_stock_required`：`CREATE CONSTRAINT TRIGGER nursing_stock_required AFTER INSERT ON public.adc_nursing_execution DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_stock_links()`。

## adc_patient

模型：`patients.Patient`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_no | character varying(40) | UK | 否 | — |
| name | character varying(80) | — | 否 | — |
| date_of_birth | date | — | 否 | — |
| billing_address | character varying(255) | — | 否 | — |
| phone | character varying(32) | — | 否 | — |
| email | character varying(254) | — | 否 | — |
| emergency_name | character varying(80) | — | 否 | — |
| emergency_phone | character varying(32) | — | 否 | — |
| allergy_status | character varying(12) | — | 否 | — |
| allergy_info_version | integer | — | 否 | — |
| created_in_clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_patient_allergy_info_version_check`：`CHECK ((allergy_info_version >= 0))`。
- `adc_patient_created_in_clinic_id_1a42f38a_fk_adc_clinic_id`：`FOREIGN KEY (created_in_clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_patient_no_key`：`UNIQUE (patient_no)`。
- `adc_patient_pkey`：`PRIMARY KEY (id)`。
- `allergy_version_positive`：`CHECK ((allergy_info_version >= 1))`。
- `patient_allergy_status_valid`：`CHECK (((allergy_status)::text = ANY ((ARRAY['UNKNOWN'::character varying, 'NO_KNOWN'::character varying, 'KNOWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_patient_created_in_clinic_id_1a42f38a`：`CREATE INDEX adc_patient_created_in_clinic_id_1a42f38a ON public.adc_patient USING btree (created_in_clinic_id)`。
- `adc_patient_patient_no_a79d65f0_like`：`CREATE INDEX adc_patient_patient_no_a79d65f0_like ON public.adc_patient USING btree (patient_no varchar_pattern_ops)`。
- `adc_patient_patient_no_key`：`CREATE UNIQUE INDEX adc_patient_patient_no_key ON public.adc_patient USING btree (patient_no)`。
- `adc_patient_pkey`：`CREATE UNIQUE INDEX adc_patient_pkey ON public.adc_patient USING btree (id)`。
- `patient_phone_idx`：`CREATE INDEX patient_phone_idx ON public.adc_patient USING btree (phone)`。

跨表及历史触发器：


## adc_patient_access

模型：`portal.PatientAccess`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | UK / FK | 否 | `adc_user.id` |
| patient_id | bigint | UK / FK | 否 | `adc_patient.id` |
| is_active | boolean | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_patient_access_patient_id_d7799900_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_access_patient_id_key`：`UNIQUE (patient_id)`。
- `adc_patient_access_pkey`：`PRIMARY KEY (id)`。
- `adc_patient_access_user_id_c24b5ae0_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_access_user_id_key`：`UNIQUE (user_id)`。

索引（含条件唯一索引）：

- `adc_patient_access_patient_id_key`：`CREATE UNIQUE INDEX adc_patient_access_patient_id_key ON public.adc_patient_access USING btree (patient_id)`。
- `adc_patient_access_pkey`：`CREATE UNIQUE INDEX adc_patient_access_pkey ON public.adc_patient_access USING btree (id)`。
- `adc_patient_access_user_id_key`：`CREATE UNIQUE INDEX adc_patient_access_user_id_key ON public.adc_patient_access USING btree (user_id)`。

跨表及历史触发器：


## adc_patient_allergy

模型：`patients.PatientAllergy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| allergy_id | bigint | FK | 否 | `adc_allergy.id` |
| notes | text | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_patient_allergy_allergy_id_d17f4cfd_fk_adc_allergy_id`：`FOREIGN KEY (allergy_id) REFERENCES adc_allergy(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_allergy_patient_id_597e0d3b_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_allergy_pkey`：`PRIMARY KEY (id)`。
- `patient_allergy_unique`：`UNIQUE (patient_id, allergy_id)`。

索引（含条件唯一索引）：

- `adc_patient_allergy_allergy_id_d17f4cfd`：`CREATE INDEX adc_patient_allergy_allergy_id_d17f4cfd ON public.adc_patient_allergy USING btree (allergy_id)`。
- `adc_patient_allergy_patient_id_597e0d3b`：`CREATE INDEX adc_patient_allergy_patient_id_597e0d3b ON public.adc_patient_allergy USING btree (patient_id)`。
- `adc_patient_allergy_pkey`：`CREATE UNIQUE INDEX adc_patient_allergy_pkey ON public.adc_patient_allergy USING btree (id)`。
- `patient_allergy_unique`：`CREATE UNIQUE INDEX patient_allergy_unique ON public.adc_patient_allergy USING btree (patient_id, allergy_id)`。

跨表及历史触发器：


## adc_patient_appointment_grant

模型：`portal.PatientAppointmentGrant`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| relationship_id | bigint | UK / FK | 否 | `adc_patient_relationship.id` |
| valid_from | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| is_active | boolean | — | 否 | — |
| revision | integer | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_patient_appointm_created_by_id_f89c71f9_fk_adc_user_`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_appointm_relationship_id_8e78bcef_fk_adc_patie`：`FOREIGN KEY (relationship_id) REFERENCES adc_patient_relationship(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_appointment_grant_pkey`：`PRIMARY KEY (id)`。
- `adc_patient_appointment_grant_relationship_id_key`：`UNIQUE (relationship_id)`。
- `adc_patient_appointment_grant_revision_check`：`CHECK ((revision >= 0))`。
- `appointment_grant_interval`：`CHECK ((valid_until > valid_from))`。

索引（含条件唯一索引）：

- `adc_patient_appointment_grant_created_by_id_f89c71f9`：`CREATE INDEX adc_patient_appointment_grant_created_by_id_f89c71f9 ON public.adc_patient_appointment_grant USING btree (created_by_id)`。
- `adc_patient_appointment_grant_pkey`：`CREATE UNIQUE INDEX adc_patient_appointment_grant_pkey ON public.adc_patient_appointment_grant USING btree (id)`。
- `adc_patient_appointment_grant_relationship_id_key`：`CREATE UNIQUE INDEX adc_patient_appointment_grant_relationship_id_key ON public.adc_patient_appointment_grant USING btree (relationship_id)`。

跨表及历史触发器：


## adc_patient_enrollment

模型：`portal.PatientEnrollment`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| kind | character varying(8) | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| details | jsonb | — | 否 | — |
| patient_message | character varying(500) | — | 否 | — |
| patient_id | bigint | FK | 是 | `adc_patient.id` |
| revision | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_patient_enrollment_clinic_id_507e8090_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_enrollment_patient_id_d65f565a_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_enrollment_pkey`：`PRIMARY KEY (id)`。
- `adc_patient_enrollment_revision_check`：`CHECK ((revision >= 0))`。
- `adc_patient_enrollment_user_id_994fcc37_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `enrollment_approved_patient`：`CHECK ((((patient_id IS NOT NULL) AND ((state)::text = 'APPROVED'::text)) OR ((NOT ((state)::text = 'APPROVED'::text)) AND (patient_id IS NULL))))`。
- `enrollment_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['NEW'::character varying, 'EXISTING'::character varying])::text[])))`。
- `enrollment_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'NEED_INFO'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_patient_enrollment_clinic_id_507e8090`：`CREATE INDEX adc_patient_enrollment_clinic_id_507e8090 ON public.adc_patient_enrollment USING btree (clinic_id)`。
- `adc_patient_enrollment_patient_id_d65f565a`：`CREATE INDEX adc_patient_enrollment_patient_id_d65f565a ON public.adc_patient_enrollment USING btree (patient_id)`。
- `adc_patient_enrollment_pkey`：`CREATE UNIQUE INDEX adc_patient_enrollment_pkey ON public.adc_patient_enrollment USING btree (id)`。
- `adc_patient_enrollment_user_id_994fcc37`：`CREATE INDEX adc_patient_enrollment_user_id_994fcc37 ON public.adc_patient_enrollment USING btree (user_id)`。
- `enrollment_clinic_queue`：`CREATE INDEX enrollment_clinic_queue ON public.adc_patient_enrollment USING btree (clinic_id, state, created_at)`。
- `one_open_patient_enrollment`：`CREATE UNIQUE INDEX one_open_patient_enrollment ON public.adc_patient_enrollment USING btree (user_id) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'NEED_INFO'::character varying])::text[]))`。

跨表及历史触发器：


## adc_patient_enrollment_event

模型：`portal.PatientEnrollmentEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| enrollment_id | bigint | FK | 否 | `adc_patient_enrollment.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| basis | character varying(32) | — | 否 | — |
| reference | character varying(160) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_patient_enrollme_enrollment_id_b07bf119_fk_adc_patie`：`FOREIGN KEY (enrollment_id) REFERENCES adc_patient_enrollment(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_enrollment_event_actor_id_2a471e5b_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_enrollment_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_patient_enrollment_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_patient_enrollment_event_actor_id_2a471e5b`：`CREATE INDEX adc_patient_enrollment_event_actor_id_2a471e5b ON public.adc_patient_enrollment_event USING btree (actor_id)`。
- `adc_patient_enrollment_event_enrollment_id_b07bf119`：`CREATE INDEX adc_patient_enrollment_event_enrollment_id_b07bf119 ON public.adc_patient_enrollment_event USING btree (enrollment_id)`。
- `adc_patient_enrollment_event_operation_id_key`：`CREATE UNIQUE INDEX adc_patient_enrollment_event_operation_id_key ON public.adc_patient_enrollment_event USING btree (operation_id)`。
- `adc_patient_enrollment_event_pkey`：`CREATE UNIQUE INDEX adc_patient_enrollment_event_pkey ON public.adc_patient_enrollment_event USING btree (id)`。

跨表及历史触发器：

- `patient_enrollment_history`：`CREATE TRIGGER patient_enrollment_history BEFORE DELETE OR UPDATE ON public.adc_patient_enrollment_event FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_patient_relationship

模型：`portal.PatientRelationship`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| related_name | character varying(100) | — | 否 | — |
| kind | character varying(16) | — | 否 | — |
| delegate_user_id | bigint | FK | 是 | `adc_user.id` |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_patient_relation_delegate_user_id_3d5b9998_fk_adc_user_`：`FOREIGN KEY (delegate_user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_relationship_clinic_id_d6a7f7d6_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_relationship_created_by_id_5c86f3ee_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_relationship_patient_id_4f0407f3_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_relationship_pkey`：`PRIMARY KEY (id)`。
- `adc_patient_relationship_revision_check`：`CHECK ((revision >= 0))`。
- `relationship_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['PARENT'::character varying, 'GUARDIAN'::character varying, 'DELEGATE'::character varying, 'FAMILY'::character varying, 'CONTACT'::character varying])::text[])))`。
- `relationship_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'VERIFIED'::character varying, 'SUSPENDED'::character varying, 'REJECTED'::character varying, 'REVOKED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_patient_relationship_clinic_id_d6a7f7d6`：`CREATE INDEX adc_patient_relationship_clinic_id_d6a7f7d6 ON public.adc_patient_relationship USING btree (clinic_id)`。
- `adc_patient_relationship_created_by_id_5c86f3ee`：`CREATE INDEX adc_patient_relationship_created_by_id_5c86f3ee ON public.adc_patient_relationship USING btree (created_by_id)`。
- `adc_patient_relationship_delegate_user_id_3d5b9998`：`CREATE INDEX adc_patient_relationship_delegate_user_id_3d5b9998 ON public.adc_patient_relationship USING btree (delegate_user_id)`。
- `adc_patient_relationship_patient_id_4f0407f3`：`CREATE INDEX adc_patient_relationship_patient_id_4f0407f3 ON public.adc_patient_relationship USING btree (patient_id)`。
- `adc_patient_relationship_pkey`：`CREATE UNIQUE INDEX adc_patient_relationship_pkey ON public.adc_patient_relationship USING btree (id)`。
- `relationship_clinic_queue`：`CREATE INDEX relationship_clinic_queue ON public.adc_patient_relationship USING btree (clinic_id, state, created_at)`。

跨表及历史触发器：


## adc_patient_relationship_event

模型：`portal.PatientRelationshipEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| relationship_id | bigint | FK | 否 | `adc_patient_relationship.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| prior_state | character varying(16) | — | 否 | — |
| resulting_state | character varying(16) | — | 否 | — |
| basis | character varying(32) | — | 否 | — |
| reference | character varying(160) | — | 否 | — |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_patient_relation_relationship_id_d583103f_fk_adc_patie`：`FOREIGN KEY (relationship_id) REFERENCES adc_patient_relationship(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_relationship_event_actor_id_49fee078_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_patient_relationship_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_patient_relationship_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_patient_relationship_event_actor_id_49fee078`：`CREATE INDEX adc_patient_relationship_event_actor_id_49fee078 ON public.adc_patient_relationship_event USING btree (actor_id)`。
- `adc_patient_relationship_event_operation_id_key`：`CREATE UNIQUE INDEX adc_patient_relationship_event_operation_id_key ON public.adc_patient_relationship_event USING btree (operation_id)`。
- `adc_patient_relationship_event_pkey`：`CREATE UNIQUE INDEX adc_patient_relationship_event_pkey ON public.adc_patient_relationship_event USING btree (id)`。
- `adc_patient_relationship_event_relationship_id_d583103f`：`CREATE INDEX adc_patient_relationship_event_relationship_id_d583103f ON public.adc_patient_relationship_event USING btree (relationship_id)`。

跨表及历史触发器：

- `relationship_history`：`CREATE TRIGGER relationship_history BEFORE DELETE OR UPDATE ON public.adc_patient_relationship_event FOR EACH ROW EXECUTE FUNCTION adc_relationship_history_guard()`。

## adc_payment_account

模型：`finance.PaymentAccount`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| code | character varying(40) | — | 否 | — |
| method | character varying(16) | — | 否 | — |
| is_active | boolean | — | 否 | — |
| lock_version | integer | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| last_operation_id | uuid | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_payment_account_clinic_id_89887fe7_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_payment_account_created_by_id_170a44d2_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_payment_account_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_payment_account_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_payment_account_pkey`：`PRIMARY KEY (id)`。
- `payment_account_code_unique`：`UNIQUE (clinic_id, code)`。
- `payment_account_method_valid`：`CHECK (((method)::text = ANY ((ARRAY['CASH'::character varying, 'CARD'::character varying, 'BANK_TRANSFER'::character varying, 'E_WALLET'::character varying, 'OTHER'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_payment_account_clinic_id_89887fe7`：`CREATE INDEX adc_payment_account_clinic_id_89887fe7 ON public.adc_payment_account USING btree (clinic_id)`。
- `adc_payment_account_created_by_id_170a44d2`：`CREATE INDEX adc_payment_account_created_by_id_170a44d2 ON public.adc_payment_account USING btree (created_by_id)`。
- `adc_payment_account_operation_id_key`：`CREATE UNIQUE INDEX adc_payment_account_operation_id_key ON public.adc_payment_account USING btree (operation_id)`。
- `adc_payment_account_pkey`：`CREATE UNIQUE INDEX adc_payment_account_pkey ON public.adc_payment_account USING btree (id)`。
- `payment_account_code_unique`：`CREATE UNIQUE INDEX payment_account_code_unique ON public.adc_payment_account USING btree (clinic_id, code)`。

跨表及历史触发器：

- `payment_account_history`：`CREATE TRIGGER payment_account_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_payment_account FOR EACH ROW EXECUTE FUNCTION adc_financial_evidence_guard()`。

## adc_pdf_job_lease

模型：`clinical.PdfJobLease`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| archive_submission_id | bigint | UK / FK | 是 | `adc_archive_submission.id` |
| record_copy_request_id | bigint | UK / FK | 是 | `adc_record_copy_request.id` |
| token | uuid | UK | 否 | — |
| lease_until | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_pdf_job_lease_archive_submission_i_4a123aa9_fk_adc_archi`：`FOREIGN KEY (archive_submission_id) REFERENCES adc_archive_submission(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pdf_job_lease_archive_submission_id_key`：`UNIQUE (archive_submission_id)`。
- `adc_pdf_job_lease_pkey`：`PRIMARY KEY (id)`。
- `adc_pdf_job_lease_record_copy_request__46e3a80a_fk_adc_recor`：`FOREIGN KEY (record_copy_request_id) REFERENCES adc_record_copy_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pdf_job_lease_record_copy_request_id_key`：`UNIQUE (record_copy_request_id)`。
- `adc_pdf_job_lease_token_key`：`UNIQUE (token)`。
- `pdf_job_lease_exactly_one_source`：`CHECK ((((archive_submission_id IS NOT NULL) AND (record_copy_request_id IS NULL)) OR ((archive_submission_id IS NULL) AND (record_copy_request_id IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_pdf_job_lease_archive_submission_id_key`：`CREATE UNIQUE INDEX adc_pdf_job_lease_archive_submission_id_key ON public.adc_pdf_job_lease USING btree (archive_submission_id)`。
- `adc_pdf_job_lease_pkey`：`CREATE UNIQUE INDEX adc_pdf_job_lease_pkey ON public.adc_pdf_job_lease USING btree (id)`。
- `adc_pdf_job_lease_record_copy_request_id_key`：`CREATE UNIQUE INDEX adc_pdf_job_lease_record_copy_request_id_key ON public.adc_pdf_job_lease USING btree (record_copy_request_id)`。
- `adc_pdf_job_lease_token_key`：`CREATE UNIQUE INDEX adc_pdf_job_lease_token_key ON public.adc_pdf_job_lease USING btree (token)`。

跨表及历史触发器：


## adc_performed_procedure

模型：`clinical.PerformedProcedure`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| preflight_id | bigint | UK / FK | 是 | `adc_treatment_preflight.id` |
| encounter_id | bigint | FK | 否 | `adc_clinical_encounter.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| step_version_id | bigint | FK | 是 | `adc_plan_step_version.id` |
| treatment_type_id | bigint | FK | 否 | `adc_treatment_type.id` |
| quantity | numeric(12,3) | — | 否 | — |
| tooth | smallint | — | 是 | — |
| surface | character varying(6) | — | 否 | — |
| progress | character varying(16) | — | 否 | — |
| charge_mode | character varying(16) | — | 否 | — |
| reason | character varying(1000) | — | 否 | — |
| charge_line_id | bigint | UK / FK | 是 | `adc_treatment_record.id` |
| charge_snapshot | jsonb | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| observed_at | timestamp with time zone | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |

数据库约束：

- `actual_preflight_or_gap`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_proced_charge_line_id_5b1f15b5_fk_adc_treat`：`FOREIGN KEY (charge_line_id) REFERENCES adc_treatment_record(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_proced_encounter_id_2ff61633_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_proced_preflight_id_cc0ebf64_fk_adc_treat`：`FOREIGN KEY (preflight_id) REFERENCES adc_treatment_preflight(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_proced_source_record_id_799b593f_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_proced_step_version_id_8eb9ab3d_fk_adc_plan_`：`FOREIGN KEY (step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_proced_treatment_type_id_8b8e35ad_fk_adc_treat`：`FOREIGN KEY (treatment_type_id) REFERENCES adc_treatment_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_procedure_charge_line_id_key`：`UNIQUE (charge_line_id)`。
- `adc_performed_procedure_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_performed_procedure_pkey`：`PRIMARY KEY (id)`。
- `adc_performed_procedure_preflight_id_key`：`UNIQUE (preflight_id)`。
- `adc_performed_procedure_recorded_by_id_d24e64ff_fk_adc_user_id`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_performed_procedure_revision_check`：`CHECK ((revision >= 0))`。
- `adc_performed_procedure_tooth_check`：`CHECK ((tooth >= 0))`。
- `performed_charge_link_valid`：`CHECK ((((charge_line_id IS NULL) AND ((charge_mode)::text = 'NO_CHARGE'::text)) OR ((charge_line_id IS NOT NULL) AND ((charge_mode)::text = 'CHARGE'::text)) OR ((charge_line_id IS NULL) AND ((charge_mode)::text = 'CHARGE'::text) AND ((state)::text = 'VOIDED'::text))))`。
- `performed_location_valid`：`CHECK (((((surface)::text = ''::text) AND (tooth IS NULL)) OR (tooth = ANY (ARRAY[11, 12, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26, 27, 28, 31, 32, 33, 34, 35, 36, 37, 38, 41, 42, 43, 44, 45, 46, 47, 48, 51, 52, 53, 54, 55, 61, 62, 63, 64, 65, 71, 72, 73, 74, 75, 81, 82, 83, 84, 85]))))`。
- `performed_not_future`：`CHECK ((observed_at <= recorded_at))`。
- `performed_progress_valid`：`CHECK (((progress)::text = ANY ((ARRAY['PARTIAL'::character varying, 'COMPLETE'::character varying])::text[])))`。
- `performed_quantity_positive`：`CHECK ((quantity > (0)::numeric))`。
- `performed_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['ACTIVE'::character varying, 'VOIDED'::character varying])::text[])))`。
- `performed_visit_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_performed_procedure_charge_line_id_key`：`CREATE UNIQUE INDEX adc_performed_procedure_charge_line_id_key ON public.adc_performed_procedure USING btree (charge_line_id)`。
- `adc_performed_procedure_encounter_id_2ff61633`：`CREATE INDEX adc_performed_procedure_encounter_id_2ff61633 ON public.adc_performed_procedure USING btree (encounter_id)`。
- `adc_performed_procedure_operation_id_key`：`CREATE UNIQUE INDEX adc_performed_procedure_operation_id_key ON public.adc_performed_procedure USING btree (operation_id)`。
- `adc_performed_procedure_pkey`：`CREATE UNIQUE INDEX adc_performed_procedure_pkey ON public.adc_performed_procedure USING btree (id)`。
- `adc_performed_procedure_preflight_id_key`：`CREATE UNIQUE INDEX adc_performed_procedure_preflight_id_key ON public.adc_performed_procedure USING btree (preflight_id)`。
- `adc_performed_procedure_recorded_by_id_d24e64ff`：`CREATE INDEX adc_performed_procedure_recorded_by_id_d24e64ff ON public.adc_performed_procedure USING btree (recorded_by_id)`。
- `adc_performed_procedure_source_record_id_799b593f`：`CREATE INDEX adc_performed_procedure_source_record_id_799b593f ON public.adc_performed_procedure USING btree (source_record_id)`。
- `adc_performed_procedure_step_version_id_8eb9ab3d`：`CREATE INDEX adc_performed_procedure_step_version_id_8eb9ab3d ON public.adc_performed_procedure USING btree (step_version_id)`。
- `adc_performed_procedure_treatment_type_id_8b8e35ad`：`CREATE INDEX adc_performed_procedure_treatment_type_id_8b8e35ad ON public.adc_performed_procedure USING btree (treatment_type_id)`。
- `one_active_performed_step_per_visit`：`CREATE UNIQUE INDEX one_active_performed_step_per_visit ON public.adc_performed_procedure USING btree (encounter_id, step_version_id) WHERE (((state)::text = 'ACTIVE'::text) AND (step_version_id IS NOT NULL))`。

跨表及历史触发器：

- `actual_preflight_or_gap`：`CREATE CONSTRAINT TRIGGER actual_preflight_or_gap AFTER INSERT ON public.adc_performed_procedure DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_actual_preflight_guard()`。
- `performed_procedure_retained`：`CREATE TRIGGER performed_procedure_retained BEFORE DELETE OR UPDATE ON public.adc_performed_procedure FOR EACH ROW EXECUTE FUNCTION adc_performed_procedure_guard()`。
- `performed_visit_final_consistency`：`CREATE CONSTRAINT TRIGGER performed_visit_final_consistency AFTER INSERT OR UPDATE ON public.adc_performed_procedure DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_performed_final()`。

## adc_pharmacy_quote

模型：`clinical.PharmacyQuote`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| approval_id | bigint | UK / FK | 否 | `adc_prescription_decision.id` |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_prescription_duty.id` |
| operation_id | uuid | UK | 否 | — |
| reason | character varying(500) | — | 否 | — |
| prepared_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_pharmacy_quote_approval_id_b988d1c9_fk_adc_presc`：`FOREIGN KEY (approval_id) REFERENCES adc_prescription_decision(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_quote_approval_id_key`：`UNIQUE (approval_id)`。
- `adc_pharmacy_quote_duty_id_01d698e3_fk_adc_prescription_duty_id`：`FOREIGN KEY (duty_id) REFERENCES adc_prescription_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_quote_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_pharmacy_quote_pkey`：`PRIMARY KEY (id)`。
- `adc_pharmacy_quote_prepared_by_id_235134ed_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `pharmacy_quote_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_pharmacy_quote_approval_id_key`：`CREATE UNIQUE INDEX adc_pharmacy_quote_approval_id_key ON public.adc_pharmacy_quote USING btree (approval_id)`。
- `adc_pharmacy_quote_duty_id_01d698e3`：`CREATE INDEX adc_pharmacy_quote_duty_id_01d698e3 ON public.adc_pharmacy_quote USING btree (duty_id)`。
- `adc_pharmacy_quote_operation_id_key`：`CREATE UNIQUE INDEX adc_pharmacy_quote_operation_id_key ON public.adc_pharmacy_quote USING btree (operation_id)`。
- `adc_pharmacy_quote_pkey`：`CREATE UNIQUE INDEX adc_pharmacy_quote_pkey ON public.adc_pharmacy_quote USING btree (id)`。
- `adc_pharmacy_quote_prepared_by_id_235134ed`：`CREATE INDEX adc_pharmacy_quote_prepared_by_id_235134ed ON public.adc_pharmacy_quote USING btree (prepared_by_id)`。

跨表及历史触发器：

- `pharmacy_quote_complete`：`CREATE CONSTRAINT TRIGGER pharmacy_quote_complete AFTER INSERT ON public.adc_pharmacy_quote DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_pharmacy_quote_lines()`。
- `pharmacy_quote_retained`：`CREATE TRIGGER pharmacy_quote_retained BEFORE DELETE OR UPDATE ON public.adc_pharmacy_quote FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `pharmacy_quote_scope`：`CREATE TRIGGER pharmacy_quote_scope BEFORE INSERT ON public.adc_pharmacy_quote FOR EACH ROW EXECUTE FUNCTION adc_guard_pharmacy_header()`。

## adc_pharmacy_quote_line

模型：`clinical.PharmacyQuoteLine`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| quote_id | bigint | FK | 否 | `adc_pharmacy_quote.id` |
| item_id | bigint | FK | 否 | `adc_prescription_catalogue_item.id` |
| name_snapshot | character varying(100) | — | 否 | — |
| unit_snapshot | character varying(16) | — | 否 | — |
| ordered_quantity | integer | — | 否 | — |
| unit_price | numeric(10,2) | — | 否 | — |

数据库约束：

- `adc_pharmacy_quote_l_item_id_8f3143cb_fk_adc_presc`：`FOREIGN KEY (item_id) REFERENCES adc_prescription_catalogue_item(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_quote_l_quote_id_451c7b38_fk_adc_pharm`：`FOREIGN KEY (quote_id) REFERENCES adc_pharmacy_quote(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_quote_line_ordered_quantity_check`：`CHECK ((ordered_quantity >= 0))`。
- `adc_pharmacy_quote_line_pkey`：`PRIMARY KEY (id)`。
- `pharmacy_quote_item_unique`：`UNIQUE (quote_id, item_id)`。
- `pharmacy_quote_line_values`：`CHECK (((ordered_quantity >= 1) AND (ordered_quantity <= 9999) AND (unit_price > (0)::numeric)))`。

索引（含条件唯一索引）：

- `adc_pharmacy_quote_line_item_id_8f3143cb`：`CREATE INDEX adc_pharmacy_quote_line_item_id_8f3143cb ON public.adc_pharmacy_quote_line USING btree (item_id)`。
- `adc_pharmacy_quote_line_pkey`：`CREATE UNIQUE INDEX adc_pharmacy_quote_line_pkey ON public.adc_pharmacy_quote_line USING btree (id)`。
- `adc_pharmacy_quote_line_quote_id_451c7b38`：`CREATE INDEX adc_pharmacy_quote_line_quote_id_451c7b38 ON public.adc_pharmacy_quote_line USING btree (quote_id)`。
- `pharmacy_quote_item_unique`：`CREATE UNIQUE INDEX pharmacy_quote_item_unique ON public.adc_pharmacy_quote_line USING btree (quote_id, item_id)`。

跨表及历史触发器：

- `pharmacy_line_retained`：`CREATE TRIGGER pharmacy_line_retained BEFORE DELETE OR UPDATE ON public.adc_pharmacy_quote_line FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `pharmacy_line_scope`：`CREATE TRIGGER pharmacy_line_scope BEFORE INSERT ON public.adc_pharmacy_quote_line FOR EACH ROW EXECUTE FUNCTION adc_guard_pharmacy_line()`。

## adc_pharmacy_stop

模型：`clinical.PharmacyStop`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| approval_id | bigint | UK / FK | 否 | `adc_prescription_decision.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_prescription_duty.id` |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| stopped_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_pharmacy_stop_actor_id_af5d231a_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_stop_approval_id_e378eee6_fk_adc_presc`：`FOREIGN KEY (approval_id) REFERENCES adc_prescription_decision(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_stop_approval_id_key`：`UNIQUE (approval_id)`。
- `adc_pharmacy_stop_duty_id_5d061012_fk_adc_prescription_duty_id`：`FOREIGN KEY (duty_id) REFERENCES adc_prescription_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_pharmacy_stop_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_pharmacy_stop_pkey`：`PRIMARY KEY (id)`。
- `pharmacy_stop_reason`：`CHECK ((NOT ((reason)::text = ''::text)))`。

索引（含条件唯一索引）：

- `adc_pharmacy_stop_actor_id_af5d231a`：`CREATE INDEX adc_pharmacy_stop_actor_id_af5d231a ON public.adc_pharmacy_stop USING btree (actor_id)`。
- `adc_pharmacy_stop_approval_id_key`：`CREATE UNIQUE INDEX adc_pharmacy_stop_approval_id_key ON public.adc_pharmacy_stop USING btree (approval_id)`。
- `adc_pharmacy_stop_duty_id_5d061012`：`CREATE INDEX adc_pharmacy_stop_duty_id_5d061012 ON public.adc_pharmacy_stop USING btree (duty_id)`。
- `adc_pharmacy_stop_operation_id_key`：`CREATE UNIQUE INDEX adc_pharmacy_stop_operation_id_key ON public.adc_pharmacy_stop USING btree (operation_id)`。
- `adc_pharmacy_stop_pkey`：`CREATE UNIQUE INDEX adc_pharmacy_stop_pkey ON public.adc_pharmacy_stop USING btree (id)`。

跨表及历史触发器：

- `pharmacy_stop_retained`：`CREATE TRIGGER pharmacy_stop_retained BEFORE DELETE OR UPDATE ON public.adc_pharmacy_stop FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `pharmacy_stop_scope`：`CREATE TRIGGER pharmacy_stop_scope BEFORE INSERT ON public.adc_pharmacy_stop FOR EACH ROW EXECUTE FUNCTION adc_guard_pharmacy_header()`。

## adc_plan_appointment

模型：`clinical.PlanAppointment`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| instruction_id | bigint | FK | 否 | `adc_next_visit_instruction.id` |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| report_followup_id | bigint | FK | 是 | `adc_examination_followup.id` |
| linked_by_id | bigint | FK | 否 | `adc_user.id` |
| linked_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |

数据库约束：

- `adc_plan_appointment_instruction_id_f8bbb3a8_fk_adc_next_`：`FOREIGN KEY (instruction_id) REFERENCES adc_next_visit_instruction(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_appointment_linked_by_id_6a09b239_fk_adc_user_id`：`FOREIGN KEY (linked_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_appointment_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_plan_appointment_pkey`：`PRIMARY KEY (id)`。
- `adc_plan_appointment_report_followup_id_8399a868_fk_adc_exami`：`FOREIGN KEY (report_followup_id) REFERENCES adc_examination_followup(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_appointment_visit_id_22de5a49_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `next_visit_link_unique`：`UNIQUE (instruction_id, visit_id)`。

索引（含条件唯一索引）：

- `adc_plan_appointment_instruction_id_f8bbb3a8`：`CREATE INDEX adc_plan_appointment_instruction_id_f8bbb3a8 ON public.adc_plan_appointment USING btree (instruction_id)`。
- `adc_plan_appointment_linked_by_id_6a09b239`：`CREATE INDEX adc_plan_appointment_linked_by_id_6a09b239 ON public.adc_plan_appointment USING btree (linked_by_id)`。
- `adc_plan_appointment_operation_id_key`：`CREATE UNIQUE INDEX adc_plan_appointment_operation_id_key ON public.adc_plan_appointment USING btree (operation_id)`。
- `adc_plan_appointment_pkey`：`CREATE UNIQUE INDEX adc_plan_appointment_pkey ON public.adc_plan_appointment USING btree (id)`。
- `adc_plan_appointment_report_followup_id_8399a868`：`CREATE INDEX adc_plan_appointment_report_followup_id_8399a868 ON public.adc_plan_appointment USING btree (report_followup_id)`。
- `adc_plan_appointment_visit_id_22de5a49`：`CREATE INDEX adc_plan_appointment_visit_id_22de5a49 ON public.adc_plan_appointment USING btree (visit_id)`。
- `next_visit_link_unique`：`CREATE UNIQUE INDEX next_visit_link_unique ON public.adc_plan_appointment USING btree (instruction_id, visit_id)`。

跨表及历史触发器：

- `plan_appointment_retained`：`CREATE TRIGGER plan_appointment_retained BEFORE DELETE OR UPDATE ON public.adc_plan_appointment FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_plan_decision

模型：`clinical.PlanDecision`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| step_version_id | bigint | FK | 否 | `adc_plan_step_version.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| decision | character varying(16) | — | 否 | — |
| source | character varying(16) | — | 否 | — |
| proxy_version_id | bigint | FK | 是 | `adc_medical_proxy_version.id` |
| self_access_id | bigint | FK | 是 | `adc_patient_access.id` |
| source_visit_id | bigint | FK | 是 | `adc_visit.id` |
| reference | character varying(500) | — | 否 | — |
| note | character varying(1000) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_plan_decision_actor_id_204e3b5c_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_decision_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_plan_decision_pkey`：`PRIMARY KEY (id)`。
- `adc_plan_decision_proxy_version_id_cb80d74d_fk_adc_medic`：`FOREIGN KEY (proxy_version_id) REFERENCES adc_medical_proxy_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_decision_self_access_id_2d009bc5_fk_adc_patie`：`FOREIGN KEY (self_access_id) REFERENCES adc_patient_access(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_decision_source_visit_id_954ca73b_fk_adc_visit_id`：`FOREIGN KEY (source_visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_decision_step_version_id_7f9a72aa_fk_adc_plan_`：`FOREIGN KEY (step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `plan_decision_source_valid`：`CHECK ((((proxy_version_id IS NULL) AND (self_access_id IS NOT NULL) AND ((source)::text = 'SELF'::text) AND (source_visit_id IS NULL)) OR ((proxy_version_id IS NULL) AND (self_access_id IS NULL) AND ((source)::text = 'MANUAL'::text) AND (source_visit_id IS NOT NULL)) OR ((proxy_version_id IS NOT NULL) AND (self_access_id IS NULL) AND ((source)::text = 'PROXY'::text) AND (source_visit_id IS NULL)) OR ((proxy_version_id IS NOT NULL) AND (self_access_id IS NULL) AND ((source)::text = 'MANUAL_PROXY'::text) AND (source_visit_id IS NOT NULL))))`。
- `plan_decision_valid`：`CHECK (((decision)::text = ANY ((ARRAY['ACCEPTED'::character varying, 'DEFERRED'::character varying, 'DECLINED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_plan_decision_actor_id_204e3b5c`：`CREATE INDEX adc_plan_decision_actor_id_204e3b5c ON public.adc_plan_decision USING btree (actor_id)`。
- `adc_plan_decision_operation_id_key`：`CREATE UNIQUE INDEX adc_plan_decision_operation_id_key ON public.adc_plan_decision USING btree (operation_id)`。
- `adc_plan_decision_pkey`：`CREATE UNIQUE INDEX adc_plan_decision_pkey ON public.adc_plan_decision USING btree (id)`。
- `adc_plan_decision_proxy_version_id_cb80d74d`：`CREATE INDEX adc_plan_decision_proxy_version_id_cb80d74d ON public.adc_plan_decision USING btree (proxy_version_id)`。
- `adc_plan_decision_self_access_id_2d009bc5`：`CREATE INDEX adc_plan_decision_self_access_id_2d009bc5 ON public.adc_plan_decision USING btree (self_access_id)`。
- `adc_plan_decision_source_visit_id_954ca73b`：`CREATE INDEX adc_plan_decision_source_visit_id_954ca73b ON public.adc_plan_decision USING btree (source_visit_id)`。
- `adc_plan_decision_step_version_id_7f9a72aa`：`CREATE INDEX adc_plan_decision_step_version_id_7f9a72aa ON public.adc_plan_decision USING btree (step_version_id)`。

跨表及历史触发器：

- `plan_decision_retained`：`CREATE TRIGGER plan_decision_retained BEFORE DELETE OR UPDATE ON public.adc_plan_decision FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `proxy_plan_choice_scope`：`CREATE TRIGGER proxy_plan_choice_scope BEFORE INSERT ON public.adc_plan_decision FOR EACH ROW EXECUTE FUNCTION adc_proxy_plan_decision_guard()`。

## adc_plan_draft

模型：`clinical.PlanDraft`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| plan_id | bigint | UK / FK | 否 | `adc_treatment_plan.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| base_version_id | bigint | FK | 是 | `adc_plan_version.id` |
| saved_by_id | bigint | FK | 否 | `adc_user.id` |
| payload | jsonb | — | 否 | — |
| saved_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_plan_draft_base_version_id_942ffe0f_fk_adc_plan_version_id`：`FOREIGN KEY (base_version_id) REFERENCES adc_plan_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_draft_pkey`：`PRIMARY KEY (id)`。
- `adc_plan_draft_plan_id_03e2e688_fk_adc_treatment_plan_id`：`FOREIGN KEY (plan_id) REFERENCES adc_treatment_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_draft_plan_id_key`：`UNIQUE (plan_id)`。
- `adc_plan_draft_saved_by_id_81d86335_fk_adc_user_id`：`FOREIGN KEY (saved_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_draft_source_record_id_a67e5756_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_plan_draft_base_version_id_942ffe0f`：`CREATE INDEX adc_plan_draft_base_version_id_942ffe0f ON public.adc_plan_draft USING btree (base_version_id)`。
- `adc_plan_draft_pkey`：`CREATE UNIQUE INDEX adc_plan_draft_pkey ON public.adc_plan_draft USING btree (id)`。
- `adc_plan_draft_plan_id_key`：`CREATE UNIQUE INDEX adc_plan_draft_plan_id_key ON public.adc_plan_draft USING btree (plan_id)`。
- `adc_plan_draft_saved_by_id_81d86335`：`CREATE INDEX adc_plan_draft_saved_by_id_81d86335 ON public.adc_plan_draft USING btree (saved_by_id)`。
- `adc_plan_draft_source_record_id_a67e5756`：`CREATE INDEX adc_plan_draft_source_record_id_a67e5756 ON public.adc_plan_draft USING btree (source_record_id)`。

跨表及历史触发器：

- `plan_draft_identity_retained`：`CREATE TRIGGER plan_draft_identity_retained BEFORE UPDATE ON public.adc_plan_draft FOR EACH ROW EXECUTE FUNCTION adc_plan_draft_identity_guard()`。

## adc_plan_event

模型：`clinical.PlanEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(32) | — | 否 | — |
| plan_id | bigint | FK | 是 | `adc_treatment_plan.id` |
| encounter_id | bigint | FK | 是 | `adc_clinical_encounter.id` |
| decision_id | bigint | FK | 是 | `adc_plan_decision.id` |
| performed_id | bigint | FK | 是 | `adc_performed_procedure.id` |
| instruction_id | bigint | FK | 是 | `adc_next_visit_instruction.id` |
| note | character varying(1000) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_plan_event_actor_id_01033de7_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_event_decision_id_b2a40bc5_fk_adc_plan_decision_id`：`FOREIGN KEY (decision_id) REFERENCES adc_plan_decision(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_event_encounter_id_55fbda70_fk_adc_clini`：`FOREIGN KEY (encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_event_instruction_id_d5f8b47f_fk_adc_next_`：`FOREIGN KEY (instruction_id) REFERENCES adc_next_visit_instruction(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_plan_event_performed_id_99df4350_fk_adc_perfo`：`FOREIGN KEY (performed_id) REFERENCES adc_performed_procedure(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_event_pkey`：`PRIMARY KEY (id)`。
- `adc_plan_event_plan_id_632c2b2a_fk_adc_treatment_plan_id`：`FOREIGN KEY (plan_id) REFERENCES adc_treatment_plan(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_plan_event_actor_id_01033de7`：`CREATE INDEX adc_plan_event_actor_id_01033de7 ON public.adc_plan_event USING btree (actor_id)`。
- `adc_plan_event_decision_id_b2a40bc5`：`CREATE INDEX adc_plan_event_decision_id_b2a40bc5 ON public.adc_plan_event USING btree (decision_id)`。
- `adc_plan_event_encounter_id_55fbda70`：`CREATE INDEX adc_plan_event_encounter_id_55fbda70 ON public.adc_plan_event USING btree (encounter_id)`。
- `adc_plan_event_instruction_id_d5f8b47f`：`CREATE INDEX adc_plan_event_instruction_id_d5f8b47f ON public.adc_plan_event USING btree (instruction_id)`。
- `adc_plan_event_operation_id_key`：`CREATE UNIQUE INDEX adc_plan_event_operation_id_key ON public.adc_plan_event USING btree (operation_id)`。
- `adc_plan_event_performed_id_99df4350`：`CREATE INDEX adc_plan_event_performed_id_99df4350 ON public.adc_plan_event USING btree (performed_id)`。
- `adc_plan_event_pkey`：`CREATE UNIQUE INDEX adc_plan_event_pkey ON public.adc_plan_event USING btree (id)`。
- `adc_plan_event_plan_id_632c2b2a`：`CREATE INDEX adc_plan_event_plan_id_632c2b2a ON public.adc_plan_event USING btree (plan_id)`。

跨表及历史触发器：

- `plan_event_retained`：`CREATE TRIGGER plan_event_retained BEFORE DELETE OR UPDATE ON public.adc_plan_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_plan_step_version

模型：`clinical.PlanStepVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| version_id | bigint | FK | 否 | `adc_plan_version.id` |
| step_id | bigint | FK | 否 | `adc_treatment_step.id` |
| sequence | smallint | — | 否 | — |
| treatment_type_id | bigint | FK | 否 | `adc_treatment_type.id` |
| service_id | bigint | FK | 否 | `adc_booking_service.id` |
| description | character varying(1000) | — | 否 | — |
| goal | character varying(1000) | — | 否 | — |
| tooth | smallint | — | 是 | — |
| surface | character varying(6) | — | 否 | — |
| estimated_quantity | numeric(12,3) | — | 否 | — |
| estimated_unit_price | numeric(12,2) | — | 是 | — |
| estimate_note | character varying(500) | — | 否 | — |
| alternative_group | character varying(32) | — | 否 | — |
| charge_basis | character varying(20) | — | 否 | — |
| requires_lab | boolean | — | 是 | — |
| definition_snapshot | jsonb | — | 是 | — |

数据库约束：

- `adc_plan_step_versio_service_id_0102ceca_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_step_versio_treatment_type_id_5ec2a311_fk_adc_treat`：`FOREIGN KEY (treatment_type_id) REFERENCES adc_treatment_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_step_versio_version_id_7581623c_fk_adc_plan_`：`FOREIGN KEY (version_id) REFERENCES adc_plan_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_step_version_pkey`：`PRIMARY KEY (id)`。
- `adc_plan_step_version_sequence_check`：`CHECK ((sequence >= 0))`。
- `adc_plan_step_version_step_id_caf3bbdd_fk_adc_treatment_step_id`：`FOREIGN KEY (step_id) REFERENCES adc_treatment_step(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_step_version_tooth_check`：`CHECK ((tooth >= 0))`。
- `plan_charge_basis_valid`：`CHECK (((charge_basis)::text = ANY ((ARRAY['PER_EXECUTION'::character varying, 'ON_COMPLETION'::character varying])::text[])))`。
- `plan_estimate_price_nonnegative`：`CHECK (((estimated_unit_price IS NULL) OR (estimated_unit_price >= (0)::numeric)))`。
- `plan_estimate_quantity_positive`：`CHECK ((estimated_quantity > (0)::numeric))`。
- `plan_step_location_valid`：`CHECK (((((surface)::text = ''::text) AND (tooth IS NULL)) OR (tooth = ANY (ARRAY[11, 12, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26, 27, 28, 31, 32, 33, 34, 35, 36, 37, 38, 41, 42, 43, 44, 45, 46, 47, 48, 51, 52, 53, 54, 55, 61, 62, 63, 64, 65, 71, 72, 73, 74, 75, 81, 82, 83, 84, 85]))))`。
- `plan_step_sequence_bounded`：`CHECK (((sequence >= 1) AND (sequence <= 30)))`。
- `plan_step_sequence_unique`：`UNIQUE (version_id, sequence)`。
- `plan_step_version_unique`：`UNIQUE (version_id, step_id)`。

索引（含条件唯一索引）：

- `adc_plan_step_version_pkey`：`CREATE UNIQUE INDEX adc_plan_step_version_pkey ON public.adc_plan_step_version USING btree (id)`。
- `adc_plan_step_version_service_id_0102ceca`：`CREATE INDEX adc_plan_step_version_service_id_0102ceca ON public.adc_plan_step_version USING btree (service_id)`。
- `adc_plan_step_version_step_id_caf3bbdd`：`CREATE INDEX adc_plan_step_version_step_id_caf3bbdd ON public.adc_plan_step_version USING btree (step_id)`。
- `adc_plan_step_version_treatment_type_id_5ec2a311`：`CREATE INDEX adc_plan_step_version_treatment_type_id_5ec2a311 ON public.adc_plan_step_version USING btree (treatment_type_id)`。
- `adc_plan_step_version_version_id_7581623c`：`CREATE INDEX adc_plan_step_version_version_id_7581623c ON public.adc_plan_step_version USING btree (version_id)`。
- `plan_step_sequence_unique`：`CREATE UNIQUE INDEX plan_step_sequence_unique ON public.adc_plan_step_version USING btree (version_id, sequence)`。
- `plan_step_version_unique`：`CREATE UNIQUE INDEX plan_step_version_unique ON public.adc_plan_step_version USING btree (version_id, step_id)`。

跨表及历史触发器：

- `plan_step_version_retained`：`CREATE TRIGGER plan_step_version_retained BEFORE DELETE OR UPDATE ON public.adc_plan_step_version FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_plan_version

模型：`clinical.PlanVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| plan_id | bigint | FK | 否 | `adc_treatment_plan.id` |
| revision | integer | — | 否 | — |
| previous_id | bigint | UK / FK | 是 | `adc_plan_version.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| recorded_at | timestamp with time zone | — | 否 | — |
| summary | character varying(3000) | — | 否 | — |
| discussion_note | character varying(2000) | — | 否 | — |
| disclosures | jsonb | — | 否 | — |
| amendment_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_plan_version_pkey`：`PRIMARY KEY (id)`。
- `adc_plan_version_plan_id_1636067f_fk_adc_treatment_plan_id`：`FOREIGN KEY (plan_id) REFERENCES adc_treatment_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_version_previous_id_7b4b0628_fk_adc_plan_version_id`：`FOREIGN KEY (previous_id) REFERENCES adc_plan_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_version_previous_id_key`：`UNIQUE (previous_id)`。
- `adc_plan_version_recorded_by_id_2852c0ab_fk_adc_user_id`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_plan_version_revision_check`：`CHECK ((revision >= 0))`。
- `adc_plan_version_source_record_id_011ba9c8_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `plan_version_amendment_reason`：`CHECK (((previous_id IS NULL) OR (NOT ((amendment_reason)::text = ''::text))))`。
- `plan_version_not_self`：`CHECK ((NOT ((previous_id = id) AND (previous_id IS NOT NULL))))`。
- `plan_version_previous_required`：`CHECK ((((previous_id IS NULL) AND (revision = 1)) OR ((previous_id IS NOT NULL) AND (revision > 1))))`。
- `plan_version_revision_unique`：`UNIQUE (plan_id, revision)`。

索引（含条件唯一索引）：

- `adc_plan_version_pkey`：`CREATE UNIQUE INDEX adc_plan_version_pkey ON public.adc_plan_version USING btree (id)`。
- `adc_plan_version_plan_id_1636067f`：`CREATE INDEX adc_plan_version_plan_id_1636067f ON public.adc_plan_version USING btree (plan_id)`。
- `adc_plan_version_previous_id_key`：`CREATE UNIQUE INDEX adc_plan_version_previous_id_key ON public.adc_plan_version USING btree (previous_id)`。
- `adc_plan_version_recorded_by_id_2852c0ab`：`CREATE INDEX adc_plan_version_recorded_by_id_2852c0ab ON public.adc_plan_version USING btree (recorded_by_id)`。
- `adc_plan_version_source_record_id_011ba9c8`：`CREATE INDEX adc_plan_version_source_record_id_011ba9c8 ON public.adc_plan_version USING btree (source_record_id)`。
- `plan_version_revision_unique`：`CREATE UNIQUE INDEX plan_version_revision_unique ON public.adc_plan_version USING btree (plan_id, revision)`。

跨表及历史触发器：

- `plan_version_retained`：`CREATE TRIGGER plan_version_retained BEFORE DELETE OR UPDATE ON public.adc_plan_version FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_portal_booking_receipt

模型：`portal.BookingReceipt`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| nonce | uuid | UK | 否 | — |
| access_id | bigint | FK | 是 | `adc_patient_access.id` |
| appointment_grant_id | bigint | FK | 是 | `adc_patient_appointment_grant.id` |
| visit_id | bigint | UK / FK | 否 | `adc_visit.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_portal_booking_r_access_id_db4e47dc_fk_adc_patie`：`FOREIGN KEY (access_id) REFERENCES adc_patient_access(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_portal_booking_r_appointment_grant_id_9eee0a5c_fk_adc_patie`：`FOREIGN KEY (appointment_grant_id) REFERENCES adc_patient_appointment_grant(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_portal_booking_receipt_nonce_key`：`UNIQUE (nonce)`。
- `adc_portal_booking_receipt_pkey`：`PRIMARY KEY (id)`。
- `adc_portal_booking_receipt_visit_id_284edf2a_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_portal_booking_receipt_visit_id_key`：`UNIQUE (visit_id)`。
- `booking_receipt_one_authority`：`CHECK ((((access_id IS NOT NULL) AND (appointment_grant_id IS NULL)) OR ((access_id IS NULL) AND (appointment_grant_id IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_portal_booking_receipt_access_id_db4e47dc`：`CREATE INDEX adc_portal_booking_receipt_access_id_db4e47dc ON public.adc_portal_booking_receipt USING btree (access_id)`。
- `adc_portal_booking_receipt_appointment_grant_id_9eee0a5c`：`CREATE INDEX adc_portal_booking_receipt_appointment_grant_id_9eee0a5c ON public.adc_portal_booking_receipt USING btree (appointment_grant_id)`。
- `adc_portal_booking_receipt_nonce_key`：`CREATE UNIQUE INDEX adc_portal_booking_receipt_nonce_key ON public.adc_portal_booking_receipt USING btree (nonce)`。
- `adc_portal_booking_receipt_pkey`：`CREATE UNIQUE INDEX adc_portal_booking_receipt_pkey ON public.adc_portal_booking_receipt USING btree (id)`。
- `adc_portal_booking_receipt_visit_id_key`：`CREATE UNIQUE INDEX adc_portal_booking_receipt_visit_id_key ON public.adc_portal_booking_receipt USING btree (visit_id)`。

跨表及历史触发器：


## adc_prescription

模型：`clinical.Prescription`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | UK / FK | 否 | `adc_visit.id` |
| prescriber_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_prescription_pkey`：`PRIMARY KEY (id)`。
- `adc_prescription_prescriber_id_3457c2af_fk_adc_user_id`：`FOREIGN KEY (prescriber_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_visit_id_9471f26c_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_visit_id_key`：`UNIQUE (visit_id)`。

索引（含条件唯一索引）：

- `adc_prescription_pkey`：`CREATE UNIQUE INDEX adc_prescription_pkey ON public.adc_prescription USING btree (id)`。
- `adc_prescription_prescriber_id_3457c2af`：`CREATE INDEX adc_prescription_prescriber_id_3457c2af ON public.adc_prescription USING btree (prescriber_id)`。
- `adc_prescription_visit_id_key`：`CREATE UNIQUE INDEX adc_prescription_visit_id_key ON public.adc_prescription USING btree (visit_id)`。

跨表及历史触发器：

- `rx_header_retained`：`CREATE TRIGGER rx_header_retained BEFORE DELETE OR UPDATE ON public.adc_prescription FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_prescription_catalogue_item

模型：`clinical.PrescriptionCatalogueItem`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| code | character varying(30) | — | 否 | — |
| name | character varying(100) | — | 否 | — |
| strength | character varying(60) | — | 否 | — |
| dose_unit | character varying(16) | — | 否 | — |
| quantity_unit | character varying(16) | — | 否 | — |
| route | character varying(12) | — | 否 | — |
| is_active | boolean | — | 否 | — |
| rehearsal_unit_price | numeric(10,2) | — | 是 | — |

数据库约束：

- `adc_prescription_cat_clinic_id_9b010dcf_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_catalogue_item_pkey`：`PRIMARY KEY (id)`。
- `rx_catalogue_clinic_code`：`UNIQUE (clinic_id, code)`。
- `rx_catalogue_rehearsal_price`：`CHECK (((rehearsal_unit_price IS NULL) OR (rehearsal_unit_price > (0)::numeric)))`。
- `rx_catalogue_route`：`CHECK (((route)::text = ANY ((ARRAY['ORAL'::character varying, 'LOCAL'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_prescription_catalogue_item_clinic_id_9b010dcf`：`CREATE INDEX adc_prescription_catalogue_item_clinic_id_9b010dcf ON public.adc_prescription_catalogue_item USING btree (clinic_id)`。
- `adc_prescription_catalogue_item_pkey`：`CREATE UNIQUE INDEX adc_prescription_catalogue_item_pkey ON public.adc_prescription_catalogue_item USING btree (id)`。
- `rx_catalogue_clinic_code`：`CREATE UNIQUE INDEX rx_catalogue_clinic_code ON public.adc_prescription_catalogue_item USING btree (clinic_id, code)`。

跨表及历史触发器：


## adc_prescription_decision

模型：`clinical.PrescriptionDecision`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| version_id | bigint | UK / FK | 否 | `adc_prescription_version.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_prescription_duty.id` |
| action | character varying(12) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| decided_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_prescription_dec_duty_id_75989e14_fk_adc_presc`：`FOREIGN KEY (duty_id) REFERENCES adc_prescription_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_dec_version_id_15095758_fk_adc_presc`：`FOREIGN KEY (version_id) REFERENCES adc_prescription_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_decision_actor_id_cdee30df_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_decision_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_prescription_decision_pkey`：`PRIMARY KEY (id)`。
- `adc_prescription_decision_version_id_key`：`UNIQUE (version_id)`。
- `rx_decision_content`：`CHECK ((((action)::text = ANY ((ARRAY['APPROVED'::character varying, 'RETURNED'::character varying, 'REJECTED'::character varying, 'WITHDRAWN'::character varying])::text[])) AND (NOT ((reason)::text = ''::text))))`。

索引（含条件唯一索引）：

- `adc_prescription_decision_actor_id_cdee30df`：`CREATE INDEX adc_prescription_decision_actor_id_cdee30df ON public.adc_prescription_decision USING btree (actor_id)`。
- `adc_prescription_decision_duty_id_75989e14`：`CREATE INDEX adc_prescription_decision_duty_id_75989e14 ON public.adc_prescription_decision USING btree (duty_id)`。
- `adc_prescription_decision_operation_id_key`：`CREATE UNIQUE INDEX adc_prescription_decision_operation_id_key ON public.adc_prescription_decision USING btree (operation_id)`。
- `adc_prescription_decision_pkey`：`CREATE UNIQUE INDEX adc_prescription_decision_pkey ON public.adc_prescription_decision USING btree (id)`。
- `adc_prescription_decision_version_id_key`：`CREATE UNIQUE INDEX adc_prescription_decision_version_id_key ON public.adc_prescription_decision USING btree (version_id)`。

跨表及历史触发器：

- `rx_decision_retained`：`CREATE TRIGGER rx_decision_retained BEFORE DELETE OR UPDATE ON public.adc_prescription_decision FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `rx_decision_scope`：`CREATE TRIGGER rx_decision_scope BEFORE INSERT ON public.adc_prescription_decision FOR EACH ROW EXECUTE FUNCTION adc_prescription_decision_guard()`。

## adc_prescription_duty

模型：`clinical.PrescriptionDuty`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| kind | character varying(12) | — | 否 | — |
| reference | character varying(120) | — | 否 | — |
| valid_from | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| revoked_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_prescription_duty_clinic_id_1de2b15c_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_duty_pkey`：`PRIMARY KEY (id)`。
- `adc_prescription_duty_user_id_03c6835f_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `rx_duty_kind`：`CHECK (((kind)::text = ANY ((ARRAY['PRESCRIBE'::character varying, 'REVIEW'::character varying, 'DISPENSE'::character varying])::text[])))`。
- `rx_duty_period`：`CHECK ((valid_until > valid_from))`。

索引（含条件唯一索引）：

- `adc_prescription_duty_clinic_id_1de2b15c`：`CREATE INDEX adc_prescription_duty_clinic_id_1de2b15c ON public.adc_prescription_duty USING btree (clinic_id)`。
- `adc_prescription_duty_pkey`：`CREATE UNIQUE INDEX adc_prescription_duty_pkey ON public.adc_prescription_duty USING btree (id)`。
- `adc_prescription_duty_user_id_03c6835f`：`CREATE INDEX adc_prescription_duty_user_id_03c6835f ON public.adc_prescription_duty USING btree (user_id)`。
- `rx_duty_one_unrevoked`：`CREATE UNIQUE INDEX rx_duty_one_unrevoked ON public.adc_prescription_duty USING btree (user_id, clinic_id, kind) WHERE (revoked_at IS NULL)`。

跨表及历史触发器：


## adc_prescription_version

模型：`clinical.PrescriptionVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| prescription_id | bigint | FK | 否 | `adc_prescription.id` |
| number | integer | — | 否 | — |
| record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| prescriber_duty_id | bigint | FK | 否 | `adc_prescription_duty.id` |
| clinical_scope_id | bigint | FK | 否 | `adc_professional_authorization.id` |
| clinical_scope_revision | integer | — | 否 | — |
| indication | character varying(500) | — | 否 | — |
| items | jsonb | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| submitted_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_prescription_ver_clinical_scope_id_6147dcd8_fk_adc_profe`：`FOREIGN KEY (clinical_scope_id) REFERENCES adc_professional_authorization(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_ver_prescriber_duty_id_9bf51d8b_fk_adc_presc`：`FOREIGN KEY (prescriber_duty_id) REFERENCES adc_prescription_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_ver_prescription_id_66acd23f_fk_adc_presc`：`FOREIGN KEY (prescription_id) REFERENCES adc_prescription(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_ver_record_id_5d14abca_fk_adc_clini`：`FOREIGN KEY (record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_prescription_version_clinical_scope_revision_check`：`CHECK ((clinical_scope_revision >= 0))`。
- `adc_prescription_version_number_check`：`CHECK ((number >= 0))`。
- `adc_prescription_version_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_prescription_version_pkey`：`PRIMARY KEY (id)`。
- `rx_version_content`：`CHECK (((number >= 1) AND (NOT ((indication)::text = ''::text))))`。
- `rx_version_number_unique`：`UNIQUE (prescription_id, number)`。

索引（含条件唯一索引）：

- `adc_prescription_version_clinical_scope_id_6147dcd8`：`CREATE INDEX adc_prescription_version_clinical_scope_id_6147dcd8 ON public.adc_prescription_version USING btree (clinical_scope_id)`。
- `adc_prescription_version_operation_id_key`：`CREATE UNIQUE INDEX adc_prescription_version_operation_id_key ON public.adc_prescription_version USING btree (operation_id)`。
- `adc_prescription_version_pkey`：`CREATE UNIQUE INDEX adc_prescription_version_pkey ON public.adc_prescription_version USING btree (id)`。
- `adc_prescription_version_prescriber_duty_id_9bf51d8b`：`CREATE INDEX adc_prescription_version_prescriber_duty_id_9bf51d8b ON public.adc_prescription_version USING btree (prescriber_duty_id)`。
- `adc_prescription_version_prescription_id_66acd23f`：`CREATE INDEX adc_prescription_version_prescription_id_66acd23f ON public.adc_prescription_version USING btree (prescription_id)`。
- `adc_prescription_version_record_id_5d14abca`：`CREATE INDEX adc_prescription_version_record_id_5d14abca ON public.adc_prescription_version USING btree (record_id)`。
- `rx_version_number_unique`：`CREATE UNIQUE INDEX rx_version_number_unique ON public.adc_prescription_version USING btree (prescription_id, number)`。

跨表及历史触发器：

- `rx_version_retained`：`CREATE TRIGGER rx_version_retained BEFORE DELETE OR UPDATE ON public.adc_prescription_version FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `rx_version_scope`：`CREATE TRIGGER rx_version_scope BEFORE INSERT ON public.adc_prescription_version FOR EACH ROW EXECUTE FUNCTION adc_prescription_version_guard()`。

## adc_procedure_gap

模型：`clinical.ProcedureGap`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| performed_id | bigint | UK / FK | 否 | `adc_performed_procedure.id` |
| reason | character varying(1000) | — | 否 | — |
| missing | jsonb | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| recorded_at | timestamp with time zone | — | 否 | — |
| state | character varying(16) | — | 否 | — |

数据库约束：

- `adc_procedure_gap_performed_id_06be4f00_fk_adc_perfo`：`FOREIGN KEY (performed_id) REFERENCES adc_performed_procedure(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_procedure_gap_performed_id_key`：`UNIQUE (performed_id)`。
- `adc_procedure_gap_pkey`：`PRIMARY KEY (id)`。
- `adc_procedure_gap_recorded_by_id_0f04cc33_fk_adc_user_id`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `procedure_gap_state`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'REVIEWED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_procedure_gap_performed_id_key`：`CREATE UNIQUE INDEX adc_procedure_gap_performed_id_key ON public.adc_procedure_gap USING btree (performed_id)`。
- `adc_procedure_gap_pkey`：`CREATE UNIQUE INDEX adc_procedure_gap_pkey ON public.adc_procedure_gap USING btree (id)`。
- `adc_procedure_gap_recorded_by_id_0f04cc33`：`CREATE INDEX adc_procedure_gap_recorded_by_id_0f04cc33 ON public.adc_procedure_gap USING btree (recorded_by_id)`。

跨表及历史触发器：

- `procedure_gap_retained`：`CREATE TRIGGER procedure_gap_retained BEFORE DELETE OR UPDATE ON public.adc_procedure_gap FOR EACH ROW EXECUTE FUNCTION adc_procedure_gap_guard()`。

## adc_procedure_gap_review

模型：`clinical.ProcedureGapReview`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| gap_id | bigint | UK / FK | 否 | `adc_procedure_gap.id` |
| reviewer_id | bigint | FK | 否 | `adc_clinical_reviewer.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| note | character varying(1000) | — | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |

数据库约束：

- `adc_procedure_gap_re_gap_id_a8139eff_fk_adc_proce`：`FOREIGN KEY (gap_id) REFERENCES adc_procedure_gap(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_procedure_gap_re_reviewer_id_b1cb1b00_fk_adc_clini`：`FOREIGN KEY (reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_procedure_gap_review_actor_id_3cf08d36_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_procedure_gap_review_gap_id_key`：`UNIQUE (gap_id)`。
- `adc_procedure_gap_review_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_procedure_gap_review_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_procedure_gap_review_actor_id_3cf08d36`：`CREATE INDEX adc_procedure_gap_review_actor_id_3cf08d36 ON public.adc_procedure_gap_review USING btree (actor_id)`。
- `adc_procedure_gap_review_gap_id_key`：`CREATE UNIQUE INDEX adc_procedure_gap_review_gap_id_key ON public.adc_procedure_gap_review USING btree (gap_id)`。
- `adc_procedure_gap_review_operation_id_key`：`CREATE UNIQUE INDEX adc_procedure_gap_review_operation_id_key ON public.adc_procedure_gap_review USING btree (operation_id)`。
- `adc_procedure_gap_review_pkey`：`CREATE UNIQUE INDEX adc_procedure_gap_review_pkey ON public.adc_procedure_gap_review USING btree (id)`。
- `adc_procedure_gap_review_reviewer_id_b1cb1b00`：`CREATE INDEX adc_procedure_gap_review_reviewer_id_b1cb1b00 ON public.adc_procedure_gap_review USING btree (reviewer_id)`。

跨表及历史触发器：

- `gap_review_retained`：`CREATE TRIGGER gap_review_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_procedure_gap_review FOR EACH ROW EXECUTE FUNCTION adc_gap_review_guard()`。

## adc_professional_authorization

模型：`clinical.ProfessionalAuthorization`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| service_id | bigint | FK | 是 | `adc_booking_service.id` |
| source_kind | character varying(16) | — | 否 | — |
| source_reference | character varying(160) | — | 否 | — |
| issuer | character varying(160) | — | 否 | — |
| credential_from | timestamp with time zone | — | 否 | — |
| credential_until | timestamp with time zone | — | 否 | — |
| valid_from | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| can_read | boolean | — | 否 | — |
| can_record | boolean | — | 否 | — |
| can_refer | boolean | — | 否 | — |
| state | character varying(16) | — | 否 | — |
| revision | integer | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_professional_aut_clinic_id_8db4817c_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_professional_aut_created_by_id_ef1e785b_fk_adc_user_`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_professional_aut_service_id_db7528c5_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_professional_authorization_pkey`：`PRIMARY KEY (id)`。
- `adc_professional_authorization_revision_check`：`CHECK ((revision >= 0))`。
- `adc_professional_authorization_user_id_6dbddcb3_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `professional_requires_read`：`CHECK (can_read)`。
- `professional_source_valid`：`CHECK (((source_kind)::text = ANY ((ARRAY['REGISTRY'::character varying, 'DOCUMENT'::character varying, 'SYNTHETIC'::character varying])::text[])))`。
- `professional_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'REJECTED'::character varying, 'SUSPENDED'::character varying, 'REVOKED'::character varying])::text[])))`。
- `professional_within_evidence`：`CHECK (((valid_until > valid_from) AND (valid_from >= credential_from) AND (valid_until <= credential_until)))`。

索引（含条件唯一索引）：

- `adc_professional_authorization_clinic_id_8db4817c`：`CREATE INDEX adc_professional_authorization_clinic_id_8db4817c ON public.adc_professional_authorization USING btree (clinic_id)`。
- `adc_professional_authorization_created_by_id_ef1e785b`：`CREATE INDEX adc_professional_authorization_created_by_id_ef1e785b ON public.adc_professional_authorization USING btree (created_by_id)`。
- `adc_professional_authorization_pkey`：`CREATE UNIQUE INDEX adc_professional_authorization_pkey ON public.adc_professional_authorization USING btree (id)`。
- `adc_professional_authorization_service_id_db7528c5`：`CREATE INDEX adc_professional_authorization_service_id_db7528c5 ON public.adc_professional_authorization USING btree (service_id)`。
- `adc_professional_authorization_user_id_6dbddcb3`：`CREATE INDEX adc_professional_authorization_user_id_6dbddcb3 ON public.adc_professional_authorization USING btree (user_id)`。
- `professional_action_lookup`：`CREATE INDEX professional_action_lookup ON public.adc_professional_authorization USING btree (user_id, clinic_id, state)`。

跨表及历史触发器：

- `professional_source_history`：`CREATE TRIGGER professional_source_history BEFORE DELETE OR UPDATE ON public.adc_professional_authorization FOR EACH ROW EXECUTE FUNCTION adc_clinical_source_guard()`。

## adc_profile_action

模型：`registry.ProfileAction`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| profile_id | bigint | FK | 是 | `adc_public_profile.id` |
| affiliation_id | bigint | FK | 是 | `adc_dentist_clinic_affiliation.id` |
| version_id | bigint | FK | 是 | `adc_profile_version.id` |
| clinic_id | bigint | FK | 是 | `adc_clinic.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| action | character varying(24) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| note | character varying(500) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_profile_action_actor_id_b008933f_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_action_affiliation_id_8d06a108_fk_adc_denti`：`FOREIGN KEY (affiliation_id) REFERENCES adc_dentist_clinic_affiliation(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_action_clinic_id_f32fc922_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_action_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_profile_action_pkey`：`PRIMARY KEY (id)`。
- `adc_profile_action_profile_id_2c5f6e0a_fk_adc_public_profile_id`：`FOREIGN KEY (profile_id) REFERENCES adc_public_profile(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_action_version_id_b37b6287_fk_adc_profi`：`FOREIGN KEY (version_id) REFERENCES adc_profile_version(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_profile_action_actor_id_b008933f`：`CREATE INDEX adc_profile_action_actor_id_b008933f ON public.adc_profile_action USING btree (actor_id)`。
- `adc_profile_action_affiliation_id_8d06a108`：`CREATE INDEX adc_profile_action_affiliation_id_8d06a108 ON public.adc_profile_action USING btree (affiliation_id)`。
- `adc_profile_action_clinic_id_f32fc922`：`CREATE INDEX adc_profile_action_clinic_id_f32fc922 ON public.adc_profile_action USING btree (clinic_id)`。
- `adc_profile_action_operation_id_key`：`CREATE UNIQUE INDEX adc_profile_action_operation_id_key ON public.adc_profile_action USING btree (operation_id)`。
- `adc_profile_action_pkey`：`CREATE UNIQUE INDEX adc_profile_action_pkey ON public.adc_profile_action USING btree (id)`。
- `adc_profile_action_profile_id_2c5f6e0a`：`CREATE INDEX adc_profile_action_profile_id_2c5f6e0a ON public.adc_profile_action USING btree (profile_id)`。
- `adc_profile_action_version_id_b37b6287`：`CREATE INDEX adc_profile_action_version_id_b37b6287 ON public.adc_profile_action USING btree (version_id)`。
- `profile_action_clinic_idx`：`CREATE INDEX profile_action_clinic_idx ON public.adc_profile_action USING btree (clinic_id, action, created_at)`。

跨表及历史触发器：

- `profile_action_history`：`CREATE TRIGGER profile_action_history BEFORE DELETE OR UPDATE ON public.adc_profile_action FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_profile_media

模型：`registry.ProfileMedia`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| storage_key | character varying(255) | — | 否 | — |
| storage_sha256 | character varying(64) | — | 否 | — |
| storage_size | bigint | — | 是 | — |
| profile_id | bigint | FK | 否 | `adc_public_profile.id` |
| image | bytea | — | 否 | — |
| digest | character varying(64) | — | 否 | — |
| width | smallint | — | 否 | — |
| height | smallint | — | 否 | — |
| alt_text | character varying(160) | — | 否 | — |
| uploaded_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_profile_media_height_check`：`CHECK ((height >= 0))`。
- `adc_profile_media_pkey`：`PRIMARY KEY (id)`。
- `adc_profile_media_profile_id_06731de2_fk_adc_public_profile_id`：`FOREIGN KEY (profile_id) REFERENCES adc_public_profile(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_media_storage_size_check`：`CHECK ((storage_size >= 0))`。
- `adc_profile_media_uploaded_by_id_36546aee_fk_adc_user_id`：`FOREIGN KEY (uploaded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_media_width_check`：`CHECK ((width >= 0))`。

索引（含条件唯一索引）：

- `adc_profile_media_pkey`：`CREATE UNIQUE INDEX adc_profile_media_pkey ON public.adc_profile_media USING btree (id)`。
- `adc_profile_media_profile_id_06731de2`：`CREATE INDEX adc_profile_media_profile_id_06731de2 ON public.adc_profile_media USING btree (profile_id)`。
- `adc_profile_media_uploaded_by_id_36546aee`：`CREATE INDEX adc_profile_media_uploaded_by_id_36546aee ON public.adc_profile_media USING btree (uploaded_by_id)`。

跨表及历史触发器：

- `profile_media_history`：`CREATE TRIGGER profile_media_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_profile_media FOR EACH ROW EXECUTE FUNCTION adc_profile_private_image_guard()`。

## adc_profile_version

模型：`registry.ProfileVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| profile_id | bigint | FK | 否 | `adc_public_profile.id` |
| sequence | integer | — | 否 | — |
| content | jsonb | — | 否 | — |
| submitted_by_id | bigint | FK | 否 | `adc_user.id` |
| submitted_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_profile_version_pkey`：`PRIMARY KEY (id)`。
- `adc_profile_version_profile_id_4912bf22_fk_adc_publi`：`FOREIGN KEY (profile_id) REFERENCES adc_public_profile(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_profile_version_sequence_check`：`CHECK ((sequence >= 0))`。
- `adc_profile_version_submitted_by_id_a8104db2_fk_adc_user_id`：`FOREIGN KEY (submitted_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `profile_version_sequence`：`UNIQUE (profile_id, sequence)`。

索引（含条件唯一索引）：

- `adc_profile_version_pkey`：`CREATE UNIQUE INDEX adc_profile_version_pkey ON public.adc_profile_version USING btree (id)`。
- `adc_profile_version_profile_id_4912bf22`：`CREATE INDEX adc_profile_version_profile_id_4912bf22 ON public.adc_profile_version USING btree (profile_id)`。
- `adc_profile_version_submitted_by_id_a8104db2`：`CREATE INDEX adc_profile_version_submitted_by_id_a8104db2 ON public.adc_profile_version USING btree (submitted_by_id)`。
- `profile_version_sequence`：`CREATE UNIQUE INDEX profile_version_sequence ON public.adc_profile_version USING btree (profile_id, sequence)`。

跨表及历史触发器：

- `profile_version_history`：`CREATE TRIGGER profile_version_history BEFORE DELETE OR UPDATE ON public.adc_profile_version FOR EACH ROW EXECUTE FUNCTION adc_protect_audit()`。

## adc_public_profile

模型：`registry.PublicProfile`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| dentist_id | bigint | UK / FK | 是 | `adc_dentist.id` |
| clinic_id | bigint | UK / FK | 是 | `adc_clinic.id` |
| draft | jsonb | — | 否 | — |
| revision | integer | — | 否 | — |
| submitted_version_id | bigint | FK | 是 | `adc_profile_version.id` |
| published_version_id | bigint | FK | 是 | `adc_profile_version.id` |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_public_profile_clinic_id_fbed5e98_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_public_profile_clinic_id_key`：`UNIQUE (clinic_id)`。
- `adc_public_profile_dentist_id_6c660591_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_public_profile_dentist_id_key`：`UNIQUE (dentist_id)`。
- `adc_public_profile_pkey`：`PRIMARY KEY (id)`。
- `adc_public_profile_published_version_id_30406f0a_fk_adc_profi`：`FOREIGN KEY (published_version_id) REFERENCES adc_profile_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_public_profile_revision_check`：`CHECK ((revision >= 0))`。
- `adc_public_profile_submitted_version_id_c5e28c60_fk_adc_profi`：`FOREIGN KEY (submitted_version_id) REFERENCES adc_profile_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `public_profile_one_subject`：`CHECK ((((clinic_id IS NULL) AND (dentist_id IS NOT NULL)) OR ((clinic_id IS NOT NULL) AND (dentist_id IS NULL))))`。

索引（含条件唯一索引）：

- `adc_public_profile_clinic_id_key`：`CREATE UNIQUE INDEX adc_public_profile_clinic_id_key ON public.adc_public_profile USING btree (clinic_id)`。
- `adc_public_profile_dentist_id_key`：`CREATE UNIQUE INDEX adc_public_profile_dentist_id_key ON public.adc_public_profile USING btree (dentist_id)`。
- `adc_public_profile_pkey`：`CREATE UNIQUE INDEX adc_public_profile_pkey ON public.adc_public_profile USING btree (id)`。
- `adc_public_profile_published_version_id_30406f0a`：`CREATE INDEX adc_public_profile_published_version_id_30406f0a ON public.adc_public_profile USING btree (published_version_id)`。
- `adc_public_profile_submitted_version_id_c5e28c60`：`CREATE INDEX adc_public_profile_submitted_version_id_c5e28c60 ON public.adc_public_profile USING btree (submitted_version_id)`。

跨表及历史触发器：


## adc_qualification

模型：`registry.Qualification`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| code | character varying(24) | UK | 否 | — |
| name | character varying(120) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_qualification_code_key`：`UNIQUE (code)`。
- `adc_qualification_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_qualification_code_b4282804_like`：`CREATE INDEX adc_qualification_code_b4282804_like ON public.adc_qualification USING btree (code varchar_pattern_ops)`。
- `adc_qualification_code_key`：`CREATE UNIQUE INDEX adc_qualification_code_key ON public.adc_qualification USING btree (code)`。
- `adc_qualification_pkey`：`CREATE UNIQUE INDEX adc_qualification_pkey ON public.adc_qualification USING btree (id)`。

跨表及历史触发器：


## adc_quarter

模型：`finance.Quarter`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| lock_version | integer | — | 否 | — |
| year | smallint | — | 否 | — |
| quarter_no | smallint | — | 否 | — |
| roster_status | character varying(12) | — | 否 | — |
| roster_confirmed_by_id | bigint | FK | 是 | `adc_user.id` |
| roster_confirmed_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_quarter_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_quarter_pkey`：`PRIMARY KEY (id)`。
- `adc_quarter_quarter_no_check`：`CHECK ((quarter_no >= 0))`。
- `adc_quarter_roster_confirmed_by_id_6b58e2a2_fk_adc_user_id`：`FOREIGN KEY (roster_confirmed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_quarter_year_check`：`CHECK ((year >= 0))`。
- `quarter_confirmation_valid`：`CHECK ((((roster_confirmed_at IS NOT NULL) AND (roster_confirmed_by_id IS NOT NULL) AND ((roster_status)::text = 'CONFIRMED'::text)) OR ((roster_confirmed_at IS NULL) AND (roster_confirmed_by_id IS NULL) AND ((roster_status)::text = 'DRAFT'::text))))`。
- `quarter_range_valid`：`CHECK (((quarter_no >= 1) AND (quarter_no <= 4) AND (year >= 1900) AND (year <= 9998)))`。
- `quarter_unique`：`UNIQUE (year, quarter_no)`。

索引（含条件唯一索引）：

- `adc_quarter_pkey`：`CREATE UNIQUE INDEX adc_quarter_pkey ON public.adc_quarter USING btree (id)`。
- `adc_quarter_roster_confirmed_by_id_6b58e2a2`：`CREATE INDEX adc_quarter_roster_confirmed_by_id_6b58e2a2 ON public.adc_quarter USING btree (roster_confirmed_by_id)`。
- `quarter_unique`：`CREATE UNIQUE INDEX quarter_unique ON public.adc_quarter USING btree (year, quarter_no)`。

跨表及历史触发器：


## adc_reception_case

模型：`reception.ReceptionCase`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| caller_name | character varying(80) | — | 否 | — |
| relationship | character varying(80) | — | 否 | — |
| contact | character varying(120) | — | 否 | — |
| patient_hint | character varying(80) | — | 否 | — |
| patient_id | bigint | FK | 是 | `adc_patient.id` |
| service_id | bigint | FK | 是 | `adc_booking_service.id` |
| preferred_dentist_id | bigint | FK | 是 | `adc_dentist.id` |
| preferred_day | date | — | 是 | — |
| state | character varying(12) | — | 否 | — |
| owner_id | bigint | FK | 否 | `adc_user.id` |
| due_at | timestamp with time zone | — | 是 | — |
| reason_code | character varying(20) | — | 否 | — |
| wait_request_id | bigint | UK / FK | 是 | `adc_wait_request.id` |
| visit_id | bigint | UK / FK | 是 | `adc_visit.id` |
| revision | integer | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_reception_case_clinic_id_e09a4e35_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_created_by_id_0c6ed5d1_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_owner_id_1bc81785_fk_adc_user_id`：`FOREIGN KEY (owner_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_patient_id_e7e68ea1_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_pkey`：`PRIMARY KEY (id)`。
- `adc_reception_case_preferred_dentist_id_8875e7c0_fk_adc_denti`：`FOREIGN KEY (preferred_dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_revision_check`：`CHECK ((revision >= 0))`。
- `adc_reception_case_service_id_f58c7dde_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_visit_id_b4ba0acc_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_visit_id_key`：`UNIQUE (visit_id)`。
- `adc_reception_case_wait_request_id_b8845c5d_fk_adc_wait_`：`FOREIGN KEY (wait_request_id) REFERENCES adc_wait_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_case_wait_request_id_key`：`UNIQUE (wait_request_id)`。
- `reception_booking_fact`：`CHECK ((((patient_id IS NOT NULL) AND ((state)::text = 'BOOKED'::text) AND (visit_id IS NOT NULL)) OR ((NOT ((state)::text = 'BOOKED'::text)) AND (visit_id IS NULL))))`。
- `reception_contact_due`：`CHECK (((NOT ((state)::text = ANY ((ARRAY['CONTACT'::character varying, 'CONFIRM'::character varying, 'WAITLIST'::character varying])::text[]))) OR (due_at IS NOT NULL)))`。
- `reception_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['VERIFY'::character varying, 'CONTACT'::character varying, 'CONFIRM'::character varying, 'WAITLIST'::character varying, 'BOOKED'::character varying, 'UNBOOKED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。
- `reception_unbooked_reason`：`CHECK (((NOT ((state)::text = 'UNBOOKED'::text)) OR (NOT ((reason_code)::text = ''::text))))`。

索引（含条件唯一索引）：

- `adc_reception_case_clinic_id_e09a4e35`：`CREATE INDEX adc_reception_case_clinic_id_e09a4e35 ON public.adc_reception_case USING btree (clinic_id)`。
- `adc_reception_case_created_by_id_0c6ed5d1`：`CREATE INDEX adc_reception_case_created_by_id_0c6ed5d1 ON public.adc_reception_case USING btree (created_by_id)`。
- `adc_reception_case_owner_id_1bc81785`：`CREATE INDEX adc_reception_case_owner_id_1bc81785 ON public.adc_reception_case USING btree (owner_id)`。
- `adc_reception_case_patient_id_e7e68ea1`：`CREATE INDEX adc_reception_case_patient_id_e7e68ea1 ON public.adc_reception_case USING btree (patient_id)`。
- `adc_reception_case_pkey`：`CREATE UNIQUE INDEX adc_reception_case_pkey ON public.adc_reception_case USING btree (id)`。
- `adc_reception_case_preferred_dentist_id_8875e7c0`：`CREATE INDEX adc_reception_case_preferred_dentist_id_8875e7c0 ON public.adc_reception_case USING btree (preferred_dentist_id)`。
- `adc_reception_case_service_id_f58c7dde`：`CREATE INDEX adc_reception_case_service_id_f58c7dde ON public.adc_reception_case USING btree (service_id)`。
- `adc_reception_case_visit_id_key`：`CREATE UNIQUE INDEX adc_reception_case_visit_id_key ON public.adc_reception_case USING btree (visit_id)`。
- `adc_reception_case_wait_request_id_key`：`CREATE UNIQUE INDEX adc_reception_case_wait_request_id_key ON public.adc_reception_case USING btree (wait_request_id)`。
- `reception_worklist`：`CREATE INDEX reception_worklist ON public.adc_reception_case USING btree (clinic_id, state, due_at)`。

跨表及历史触发器：

- `reception_case_history`：`CREATE TRIGGER reception_case_history BEFORE DELETE OR UPDATE ON public.adc_reception_case FOR EACH ROW EXECUTE FUNCTION adc_reception_case_guard()`。

## adc_reception_communication

模型：`reception.ReceptionCommunication`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| case_id | bigint | FK | 否 | `adc_reception_case.id` |
| sequence | integer | — | 否 | — |
| kind | character varying(24) | — | 否 | — |
| note | character varying(2000) | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| snapshot | jsonb | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_reception_commun_case_id_15356ad0_fk_adc_recep`：`FOREIGN KEY (case_id) REFERENCES adc_reception_case(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_communication_actor_id_20d9fd03_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reception_communication_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_reception_communication_pkey`：`PRIMARY KEY (id)`。
- `adc_reception_communication_sequence_check`：`CHECK ((sequence >= 0))`。
- `reception_history_sequence`：`UNIQUE (case_id, sequence)`。

索引（含条件唯一索引）：

- `adc_reception_communication_actor_id_20d9fd03`：`CREATE INDEX adc_reception_communication_actor_id_20d9fd03 ON public.adc_reception_communication USING btree (actor_id)`。
- `adc_reception_communication_case_id_15356ad0`：`CREATE INDEX adc_reception_communication_case_id_15356ad0 ON public.adc_reception_communication USING btree (case_id)`。
- `adc_reception_communication_operation_id_key`：`CREATE UNIQUE INDEX adc_reception_communication_operation_id_key ON public.adc_reception_communication USING btree (operation_id)`。
- `adc_reception_communication_pkey`：`CREATE UNIQUE INDEX adc_reception_communication_pkey ON public.adc_reception_communication USING btree (id)`。
- `reception_history_sequence`：`CREATE UNIQUE INDEX reception_history_sequence ON public.adc_reception_communication USING btree (case_id, sequence)`。

跨表及历史触发器：

- `reception_communication_history`：`CREATE TRIGGER reception_communication_history BEFORE DELETE OR UPDATE ON public.adc_reception_communication FOR EACH ROW EXECUTE FUNCTION adc_reception_history_guard()`。

## adc_reconciliation_match

模型：`finance.ReconciliationMatch`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| cash_entry_id | bigint | FK | 否 | `adc_cash_entry.id` |
| evidence_id | bigint | FK | 否 | `adc_cash_evidence.id` |
| line_id | bigint | FK | 否 | `adc_statement_line.id` |
| state | character varying(12) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| prepared_at | timestamp with time zone | — | 否 | — |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| review_reason | character varying(500) | — | 否 | — |
| invalidated_by_id | bigint | FK | 是 | `adc_user.id` |
| invalidated_at | timestamp with time zone | — | 是 | — |
| review_operation_id | character varying(64) | — | 是 | — |

数据库约束：

- `adc_reconciliation_m_cash_entry_id_e7712714_fk_adc_cash_`：`FOREIGN KEY (cash_entry_id) REFERENCES adc_cash_entry(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reconciliation_m_evidence_id_0b34e1f3_fk_adc_cash_`：`FOREIGN KEY (evidence_id) REFERENCES adc_cash_evidence(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reconciliation_m_invalidated_by_id_9f9c0838_fk_adc_user_`：`FOREIGN KEY (invalidated_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reconciliation_m_line_id_1c015f29_fk_adc_state`：`FOREIGN KEY (line_id) REFERENCES adc_statement_line(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reconciliation_match_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_reconciliation_match_pkey`：`PRIMARY KEY (id)`。
- `adc_reconciliation_match_prepared_by_id_58e9060f_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_reconciliation_match_reviewed_by_id_897e9161_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `reconciliation_review_metadata`：`CHECK ((((invalidated_at IS NULL) AND (invalidated_by_id IS NULL) AND ((review_reason)::text = ''::text) AND (reviewed_at IS NULL) AND (reviewed_by_id IS NULL) AND ((state)::text = 'PENDING'::text)) OR ((invalidated_at IS NULL) AND (invalidated_by_id IS NULL) AND (reviewed_at IS NOT NULL) AND (reviewed_by_id IS NOT NULL) AND ((state)::text = ANY ((ARRAY['CONFIRMED'::character varying, 'REJECTED'::character varying])::text[])) AND (NOT ((review_reason)::text = ''::text))) OR ((invalidated_at IS NOT NULL) AND (invalidated_by_id IS NOT NULL) AND ((state)::text = 'STALE'::text))))`。
- `reconciliation_separate_review`：`CHECK (((reviewed_by_id IS NULL) OR (NOT ((prepared_by_id = reviewed_by_id) AND (reviewed_by_id IS NOT NULL)))))`。
- `reconciliation_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'CONFIRMED'::character varying, 'REJECTED'::character varying, 'STALE'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_reconciliation_match_cash_entry_id_e7712714`：`CREATE INDEX adc_reconciliation_match_cash_entry_id_e7712714 ON public.adc_reconciliation_match USING btree (cash_entry_id)`。
- `adc_reconciliation_match_evidence_id_0b34e1f3`：`CREATE INDEX adc_reconciliation_match_evidence_id_0b34e1f3 ON public.adc_reconciliation_match USING btree (evidence_id)`。
- `adc_reconciliation_match_invalidated_by_id_9f9c0838`：`CREATE INDEX adc_reconciliation_match_invalidated_by_id_9f9c0838 ON public.adc_reconciliation_match USING btree (invalidated_by_id)`。
- `adc_reconciliation_match_line_id_1c015f29`：`CREATE INDEX adc_reconciliation_match_line_id_1c015f29 ON public.adc_reconciliation_match USING btree (line_id)`。
- `adc_reconciliation_match_operation_id_key`：`CREATE UNIQUE INDEX adc_reconciliation_match_operation_id_key ON public.adc_reconciliation_match USING btree (operation_id)`。
- `adc_reconciliation_match_pkey`：`CREATE UNIQUE INDEX adc_reconciliation_match_pkey ON public.adc_reconciliation_match USING btree (id)`。
- `adc_reconciliation_match_prepared_by_id_58e9060f`：`CREATE INDEX adc_reconciliation_match_prepared_by_id_58e9060f ON public.adc_reconciliation_match USING btree (prepared_by_id)`。
- `adc_reconciliation_match_reviewed_by_id_897e9161`：`CREATE INDEX adc_reconciliation_match_reviewed_by_id_897e9161 ON public.adc_reconciliation_match USING btree (reviewed_by_id)`。
- `reconciliation_cash_active`：`CREATE UNIQUE INDEX reconciliation_cash_active ON public.adc_reconciliation_match USING btree (cash_entry_id) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'CONFIRMED'::character varying])::text[]))`。
- `reconciliation_line_active`：`CREATE UNIQUE INDEX reconciliation_line_active ON public.adc_reconciliation_match USING btree (line_id) WHERE ((state)::text = ANY ((ARRAY['PENDING'::character varying, 'CONFIRMED'::character varying])::text[]))`。
- `reconciliation_review_operation_unique`：`CREATE UNIQUE INDEX reconciliation_review_operation_unique ON public.adc_reconciliation_match USING btree (review_operation_id) WHERE ((review_operation_id IS NOT NULL) AND (NOT ((review_operation_id)::text = ''::text)))`。

跨表及历史触发器：

- `cash_match_statement_use`：`CREATE TRIGGER cash_match_statement_use AFTER INSERT OR UPDATE ON public.adc_reconciliation_match FOR EACH ROW EXECUTE FUNCTION adc_sync_statement_use()`。
- `reconciliation_history`：`CREATE TRIGGER reconciliation_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_reconciliation_match FOR EACH ROW EXECUTE FUNCTION adc_financial_evidence_guard()`。

## adc_record_copy_event

模型：`clinical.RecordCopyEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | FK | 否 | `adc_record_copy_request.id` |
| actor_id | bigint | FK | 是 | `adc_user.id` |
| operation_id | uuid | UK | 否 | — |
| action | character varying(24) | — | 否 | — |
| snapshot | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_record_copy_even_request_id_3f5203a0_fk_adc_recor`：`FOREIGN KEY (request_id) REFERENCES adc_record_copy_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_event_actor_id_abc60b69_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_event_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_record_copy_event_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_record_copy_event_actor_id_abc60b69`：`CREATE INDEX adc_record_copy_event_actor_id_abc60b69 ON public.adc_record_copy_event USING btree (actor_id)`。
- `adc_record_copy_event_operation_id_key`：`CREATE UNIQUE INDEX adc_record_copy_event_operation_id_key ON public.adc_record_copy_event USING btree (operation_id)`。
- `adc_record_copy_event_pkey`：`CREATE UNIQUE INDEX adc_record_copy_event_pkey ON public.adc_record_copy_event USING btree (id)`。
- `adc_record_copy_event_request_id_3f5203a0`：`CREATE INDEX adc_record_copy_event_request_id_3f5203a0 ON public.adc_record_copy_event USING btree (request_id)`。

跨表及历史触发器：

- `copy_event_retained`：`CREATE TRIGGER copy_event_retained BEFORE DELETE OR UPDATE ON public.adc_record_copy_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_record_copy_file

模型：`clinical.RecordCopyFile`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| storage_key | character varying(255) | — | 否 | — |
| storage_sha256 | character varying(64) | — | 否 | — |
| storage_size | bigint | — | 是 | — |
| request_id | bigint | UK / FK | 否 | `adc_record_copy_request.id` |
| pdf | bytea | — | 否 | — |
| sha256 | character varying(64) | — | 否 | — |
| manifest | jsonb | — | 否 | — |
| renderer | character varying(80) | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_record_copy_file_pkey`：`PRIMARY KEY (id)`。
- `adc_record_copy_file_request_id_41a3c580_fk_adc_recor`：`FOREIGN KEY (request_id) REFERENCES adc_record_copy_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_file_request_id_key`：`UNIQUE (request_id)`。
- `adc_record_copy_file_storage_size_check`：`CHECK ((storage_size >= 0))`。

索引（含条件唯一索引）：

- `adc_record_copy_file_pkey`：`CREATE UNIQUE INDEX adc_record_copy_file_pkey ON public.adc_record_copy_file USING btree (id)`。
- `adc_record_copy_file_request_id_key`：`CREATE UNIQUE INDEX adc_record_copy_file_request_id_key ON public.adc_record_copy_file USING btree (request_id)`。

跨表及历史触发器：

- `copy_file_retained`：`CREATE TRIGGER copy_file_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_record_copy_file FOR EACH ROW EXECUTE FUNCTION adc_copy_file_guard()`。

## adc_record_copy_item

模型：`clinical.RecordCopyItem`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | FK | 否 | `adc_record_copy_request.id` |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| package_id | bigint | FK | 是 | `adc_archive_package.id` |
| sections | jsonb | — | 否 | — |

数据库约束：

- `adc_record_copy_item_package_id_b3bf7c85_fk_adc_archi`：`FOREIGN KEY (package_id) REFERENCES adc_archive_package(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_item_pkey`：`PRIMARY KEY (id)`。
- `adc_record_copy_item_request_id_75187bc2_fk_adc_recor`：`FOREIGN KEY (request_id) REFERENCES adc_record_copy_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_item_visit_id_ae6d8eb9_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `copy_one_visit_scope`：`UNIQUE (request_id, visit_id)`。

索引（含条件唯一索引）：

- `adc_record_copy_item_package_id_b3bf7c85`：`CREATE INDEX adc_record_copy_item_package_id_b3bf7c85 ON public.adc_record_copy_item USING btree (package_id)`。
- `adc_record_copy_item_pkey`：`CREATE UNIQUE INDEX adc_record_copy_item_pkey ON public.adc_record_copy_item USING btree (id)`。
- `adc_record_copy_item_request_id_75187bc2`：`CREATE INDEX adc_record_copy_item_request_id_75187bc2 ON public.adc_record_copy_item USING btree (request_id)`。
- `adc_record_copy_item_visit_id_ae6d8eb9`：`CREATE INDEX adc_record_copy_item_visit_id_ae6d8eb9 ON public.adc_record_copy_item USING btree (visit_id)`。
- `copy_one_visit_scope`：`CREATE UNIQUE INDEX copy_one_visit_scope ON public.adc_record_copy_item USING btree (request_id, visit_id)`。

跨表及历史触发器：

- `copy_scope_retained`：`CREATE TRIGGER copy_scope_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_record_copy_item FOR EACH ROW EXECUTE FUNCTION adc_copy_scope_guard()`。

## adc_record_copy_request

模型：`clinical.RecordCopyRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| recipient_id | bigint | FK | 否 | `adc_user.id` |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| kind | character varying(12) | — | 否 | — |
| purpose | character varying(500) | — | 否 | — |
| recipient_name | character varying(80) | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| verified_by_id | bigint | FK | 是 | `adc_user.id` |
| verified_at | timestamp with time zone | — | 是 | — |
| verification | jsonb | — | 否 | — |
| identity_snapshot | jsonb | — | 否 | — |
| assigned_reviewer_id | bigint | FK | 是 | `adc_clinical_reviewer.id` |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| reviewed_at | timestamp with time zone | — | 是 | — |
| approval | jsonb | — | 否 | — |
| pickup_until | timestamp with time zone | — | 是 | — |
| patient_message | character varying(500) | — | 否 | — |
| generation_error | character varying(40) | — | 否 | — |
| attempts | integer | — | 否 | — |

数据库约束：

- `adc_record_copy_requ_assigned_reviewer_id_981a3eff_fk_adc_clini`：`FOREIGN KEY (assigned_reviewer_id) REFERENCES adc_clinical_reviewer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_request_attempts_check`：`CHECK ((attempts >= 0))`。
- `adc_record_copy_request_clinic_id_73bf9a9e_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_request_created_by_id_81da2763_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_request_patient_id_88bc863a_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_request_pkey`：`PRIMARY KEY (id)`。
- `adc_record_copy_request_recipient_id_ce1b6463_fk_adc_user_id`：`FOREIGN KEY (recipient_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_request_reviewed_by_id_57316395_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_record_copy_request_revision_check`：`CHECK ((revision >= 0))`。
- `adc_record_copy_request_verified_by_id_7588369b_fk_adc_user_id`：`FOREIGN KEY (verified_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `copy_applicant_kind`：`CHECK (((kind)::text = ANY ((ARRAY['SELF'::character varying, 'GUARDIAN'::character varying, 'WRITTEN'::character varying])::text[])))`。
- `copy_request_state`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'NEED_INFO'::character varying, 'REVIEW'::character varying, 'APPROVED'::character varying, 'FAILED'::character varying, 'READY'::character varying, 'DELIVERED'::character varying, 'REJECTED'::character varying, 'WITHDRAWN'::character varying, 'REVOKED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_record_copy_request_assigned_reviewer_id_981a3eff`：`CREATE INDEX adc_record_copy_request_assigned_reviewer_id_981a3eff ON public.adc_record_copy_request USING btree (assigned_reviewer_id)`。
- `adc_record_copy_request_clinic_id_73bf9a9e`：`CREATE INDEX adc_record_copy_request_clinic_id_73bf9a9e ON public.adc_record_copy_request USING btree (clinic_id)`。
- `adc_record_copy_request_created_by_id_81da2763`：`CREATE INDEX adc_record_copy_request_created_by_id_81da2763 ON public.adc_record_copy_request USING btree (created_by_id)`。
- `adc_record_copy_request_patient_id_88bc863a`：`CREATE INDEX adc_record_copy_request_patient_id_88bc863a ON public.adc_record_copy_request USING btree (patient_id)`。
- `adc_record_copy_request_pkey`：`CREATE UNIQUE INDEX adc_record_copy_request_pkey ON public.adc_record_copy_request USING btree (id)`。
- `adc_record_copy_request_recipient_id_ce1b6463`：`CREATE INDEX adc_record_copy_request_recipient_id_ce1b6463 ON public.adc_record_copy_request USING btree (recipient_id)`。
- `adc_record_copy_request_reviewed_by_id_57316395`：`CREATE INDEX adc_record_copy_request_reviewed_by_id_57316395 ON public.adc_record_copy_request USING btree (reviewed_by_id)`。
- `adc_record_copy_request_verified_by_id_7588369b`：`CREATE INDEX adc_record_copy_request_verified_by_id_7588369b ON public.adc_record_copy_request USING btree (verified_by_id)`。
- `copy_clinic_queue`：`CREATE INDEX copy_clinic_queue ON public.adc_record_copy_request USING btree (clinic_id, state, created_at)`。

跨表及历史触发器：

- `copy_request_retained`：`CREATE TRIGGER copy_request_retained BEFORE DELETE OR UPDATE ON public.adc_record_copy_request FOR EACH ROW EXECUTE FUNCTION adc_copy_request_guard()`。

## adc_resource_action

模型：`scheduling.ResourceAction`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| operation_id | uuid | UK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| kind | character varying(40) | — | 否 | — |
| result | jsonb | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_resource_action_actor_id_4236a5c5_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_action_clinic_id_3063f327_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_action_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_resource_action_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_resource_action_actor_id_4236a5c5`：`CREATE INDEX adc_resource_action_actor_id_4236a5c5 ON public.adc_resource_action USING btree (actor_id)`。
- `adc_resource_action_clinic_id_3063f327`：`CREATE INDEX adc_resource_action_clinic_id_3063f327 ON public.adc_resource_action USING btree (clinic_id)`。
- `adc_resource_action_operation_id_key`：`CREATE UNIQUE INDEX adc_resource_action_operation_id_key ON public.adc_resource_action USING btree (operation_id)`。
- `adc_resource_action_pkey`：`CREATE UNIQUE INDEX adc_resource_action_pkey ON public.adc_resource_action USING btree (id)`。

跨表及历史触发器：

- `resource_action_history`：`CREATE TRIGGER resource_action_history BEFORE DELETE OR UPDATE ON public.adc_resource_action FOR EACH ROW EXECUTE FUNCTION adc_resource_action_guard()`。

## adc_resource_binding

模型：`scheduling.ResourceBinding`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| asset_id | bigint | UK / FK | 否 | `adc_equipment_asset.id` |
| room_id | bigint | FK | 是 | `adc_treatment_room.id` |
| shared | boolean | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_resource_binding_asset_id_c8a477f6_fk_adc_equip`：`FOREIGN KEY (asset_id) REFERENCES adc_equipment_asset(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_binding_asset_id_key`：`UNIQUE (asset_id)`。
- `adc_resource_binding_pkey`：`PRIMARY KEY (id)`。
- `adc_resource_binding_room_id_bb0065c6_fk_adc_treatment_room_id`：`FOREIGN KEY (room_id) REFERENCES adc_treatment_room(id) DEFERRABLE INITIALLY DEFERRED`。
- `binding_location_valid`：`CHECK ((((room_id IS NULL) AND shared) OR ((room_id IS NOT NULL) AND (NOT shared))))`。

索引（含条件唯一索引）：

- `adc_resource_binding_asset_id_key`：`CREATE UNIQUE INDEX adc_resource_binding_asset_id_key ON public.adc_resource_binding USING btree (asset_id)`。
- `adc_resource_binding_pkey`：`CREATE UNIQUE INDEX adc_resource_binding_pkey ON public.adc_resource_binding USING btree (id)`。
- `adc_resource_binding_room_id_bb0065c6`：`CREATE INDEX adc_resource_binding_room_id_bb0065c6 ON public.adc_resource_binding USING btree (room_id)`。

跨表及历史触发器：

- `binding_business_relation`：`CREATE TRIGGER binding_business_relation BEFORE INSERT OR UPDATE ON public.adc_resource_binding FOR EACH ROW EXECUTE FUNCTION adc_scheduling_relation_guard()`。

## adc_resource_block

模型：`scheduling.ResourceBlock`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| department_id | bigint | FK | 是 | `adc_department.id` |
| room_id | bigint | FK | 是 | `adc_treatment_room.id` |
| asset_id | bigint | FK | 是 | `adc_equipment_asset.id` |
| starts_at | timestamp with time zone | — | 否 | — |
| ends_at | timestamp with time zone | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| public_notice | character varying(240) | — | 否 | — |
| is_active | boolean | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_resource_block_asset_id_e3a78bf2_fk_adc_equipment_asset_id`：`FOREIGN KEY (asset_id) REFERENCES adc_equipment_asset(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_block_clinic_id_eb5dd77d_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_block_department_id_17dcbf65_fk_adc_department_id`：`FOREIGN KEY (department_id) REFERENCES adc_department(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_block_pkey`：`PRIMARY KEY (id)`。
- `adc_resource_block_recorded_by_id_c801afa1_fk_adc_user_id`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_block_room_id_ee7b4a78_fk_adc_treatment_room_id`：`FOREIGN KEY (room_id) REFERENCES adc_treatment_room(id) DEFERRABLE INITIALLY DEFERRED`。
- `resource_block_one_target`：`CHECK ((((asset_id IS NULL) AND (department_id IS NOT NULL) AND (room_id IS NULL)) OR ((asset_id IS NULL) AND (department_id IS NULL) AND (room_id IS NOT NULL)) OR ((asset_id IS NOT NULL) AND (department_id IS NULL) AND (room_id IS NULL))))`。
- `resource_block_time_order`：`CHECK ((ends_at > starts_at))`。

索引（含条件唯一索引）：

- `adc_resource_block_asset_id_e3a78bf2`：`CREATE INDEX adc_resource_block_asset_id_e3a78bf2 ON public.adc_resource_block USING btree (asset_id)`。
- `adc_resource_block_clinic_id_eb5dd77d`：`CREATE INDEX adc_resource_block_clinic_id_eb5dd77d ON public.adc_resource_block USING btree (clinic_id)`。
- `adc_resource_block_department_id_17dcbf65`：`CREATE INDEX adc_resource_block_department_id_17dcbf65 ON public.adc_resource_block USING btree (department_id)`。
- `adc_resource_block_pkey`：`CREATE UNIQUE INDEX adc_resource_block_pkey ON public.adc_resource_block USING btree (id)`。
- `adc_resource_block_recorded_by_id_c801afa1`：`CREATE INDEX adc_resource_block_recorded_by_id_c801afa1 ON public.adc_resource_block USING btree (recorded_by_id)`。
- `adc_resource_block_room_id_ee7b4a78`：`CREATE INDEX adc_resource_block_room_id_ee7b4a78 ON public.adc_resource_block USING btree (room_id)`。

跨表及历史触发器：

- `block_business_relation`：`CREATE TRIGGER block_business_relation BEFORE INSERT OR UPDATE ON public.adc_resource_block FOR EACH ROW EXECUTE FUNCTION adc_scheduling_relation_guard()`。

## adc_resource_claim

模型：`scheduling.ResourceClaim`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| plan_id | bigint | FK | 否 | `adc_resource_plan.id` |
| asset_id | bigint | FK | 否 | `adc_equipment_asset.id` |
| starts_at | timestamp with time zone | — | 否 | — |
| ends_at | timestamp with time zone | — | 否 | — |
| kind | character varying(8) | — | 否 | — |
| expires_at | timestamp with time zone | — | 是 | — |
| active | boolean | — | 否 | — |
| released_at | timestamp with time zone | — | 是 | — |
| release_reason | character varying(40) | — | 否 | — |

数据库约束：

- `adc_resource_claim_asset_id_06d93d4c_fk_adc_equipment_asset_id`：`FOREIGN KEY (asset_id) REFERENCES adc_equipment_asset(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_claim_pkey`：`PRIMARY KEY (id)`。
- `adc_resource_claim_plan_id_7cf339be_fk_adc_resource_plan_id`：`FOREIGN KEY (plan_id) REFERENCES adc_resource_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `physical_resource_no_overlap`：`EXCLUDE USING gist (asset_id WITH =, tstzrange(starts_at, ends_at, '[)'::text) WITH &&) WHERE (active)`。
- `resource_claim_time_order`：`CHECK ((ends_at > starts_at))`。
- `resource_plan_asset_unique`：`UNIQUE (plan_id, asset_id)`。

索引（含条件唯一索引）：

- `adc_resource_claim_asset_id_06d93d4c`：`CREATE INDEX adc_resource_claim_asset_id_06d93d4c ON public.adc_resource_claim USING btree (asset_id)`。
- `adc_resource_claim_pkey`：`CREATE UNIQUE INDEX adc_resource_claim_pkey ON public.adc_resource_claim USING btree (id)`。
- `adc_resource_claim_plan_id_7cf339be`：`CREATE INDEX adc_resource_claim_plan_id_7cf339be ON public.adc_resource_claim USING btree (plan_id)`。
- `physical_resource_no_overlap`：`CREATE INDEX physical_resource_no_overlap ON public.adc_resource_claim USING gist (asset_id, tstzrange(starts_at, ends_at, '[)'::text)) WHERE active`。
- `resource_claim_lookup`：`CREATE INDEX resource_claim_lookup ON public.adc_resource_claim USING btree (asset_id, active, starts_at)`。
- `resource_plan_asset_unique`：`CREATE UNIQUE INDEX resource_plan_asset_unique ON public.adc_resource_claim USING btree (plan_id, asset_id)`。

跨表及历史触发器：

- `claim_business_relation`：`CREATE TRIGGER claim_business_relation BEFORE INSERT OR UPDATE ON public.adc_resource_claim FOR EACH ROW EXECUTE FUNCTION adc_scheduling_relation_guard()`。
- `resource_claim_history`：`CREATE TRIGGER resource_claim_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_resource_claim FOR EACH ROW EXECUTE FUNCTION adc_resource_claim_guard()`。

## adc_resource_coordination

模型：`scheduling.ResourceCoordination`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| plan_id | bigint | FK | 否 | `adc_resource_plan.id` |
| asset_id | bigint | FK | 否 | `adc_equipment_asset.id` |
| state | character varying(16) | — | 否 | — |
| owner_id | bigint | FK | 是 | `adc_user.id` |
| due_at | timestamp with time zone | — | 是 | — |
| reason | character varying(500) | — | 否 | — |
| revision | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_resource_coordin_asset_id_98f7bcfb_fk_adc_equip`：`FOREIGN KEY (asset_id) REFERENCES adc_equipment_asset(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_coordin_plan_id_e22f1263_fk_adc_resou`：`FOREIGN KEY (plan_id) REFERENCES adc_resource_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_coordination_owner_id_35c6eb42_fk_adc_user_id`：`FOREIGN KEY (owner_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_coordination_pkey`：`PRIMARY KEY (id)`。
- `adc_resource_coordination_revision_check`：`CHECK ((revision >= 0))`。

索引（含条件唯一索引）：

- `adc_resource_coordination_asset_id_98f7bcfb`：`CREATE INDEX adc_resource_coordination_asset_id_98f7bcfb ON public.adc_resource_coordination USING btree (asset_id)`。
- `adc_resource_coordination_owner_id_35c6eb42`：`CREATE INDEX adc_resource_coordination_owner_id_35c6eb42 ON public.adc_resource_coordination USING btree (owner_id)`。
- `adc_resource_coordination_pkey`：`CREATE UNIQUE INDEX adc_resource_coordination_pkey ON public.adc_resource_coordination USING btree (id)`。
- `adc_resource_coordination_plan_id_e22f1263`：`CREATE INDEX adc_resource_coordination_plan_id_e22f1263 ON public.adc_resource_coordination USING btree (plan_id)`。
- `one_open_resource_issue`：`CREATE UNIQUE INDEX one_open_resource_issue ON public.adc_resource_coordination USING btree (plan_id, asset_id) WHERE ((state)::text = ANY ((ARRAY['OPEN'::character varying, 'CONTACT'::character varying])::text[]))`。

跨表及历史触发器：


## adc_resource_plan

模型：`scheduling.ResourcePlan`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | FK | 是 | `adc_visit.id` |
| offer_id | bigint | FK | 是 | `adc_wait_offer.id` |
| service_id | bigint | FK | 否 | `adc_booking_service.id` |
| room_id | bigint | FK | 否 | `adc_treatment_room.id` |
| snapshot | jsonb | — | 否 | — |
| version | integer | — | 否 | — |
| is_current | boolean | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| recorded_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_resource_plan_offer_id_854661e0_fk_adc_wait_offer_id`：`FOREIGN KEY (offer_id) REFERENCES adc_wait_offer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_plan_pkey`：`PRIMARY KEY (id)`。
- `adc_resource_plan_recorded_by_id_6b27a921_fk_adc_user_id`：`FOREIGN KEY (recorded_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_plan_room_id_aef8a919_fk_adc_treatment_room_id`：`FOREIGN KEY (room_id) REFERENCES adc_treatment_room(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_plan_service_id_ca57362a_fk_adc_booking_service_id`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_plan_version_check`：`CHECK ((version >= 0))`。
- `adc_resource_plan_visit_id_6ba019ea_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `resource_plan_source`：`CHECK (((visit_id IS NOT NULL) OR (offer_id IS NOT NULL)))`。

索引（含条件唯一索引）：

- `adc_resource_plan_offer_id_854661e0`：`CREATE INDEX adc_resource_plan_offer_id_854661e0 ON public.adc_resource_plan USING btree (offer_id)`。
- `adc_resource_plan_pkey`：`CREATE UNIQUE INDEX adc_resource_plan_pkey ON public.adc_resource_plan USING btree (id)`。
- `adc_resource_plan_recorded_by_id_6b27a921`：`CREATE INDEX adc_resource_plan_recorded_by_id_6b27a921 ON public.adc_resource_plan USING btree (recorded_by_id)`。
- `adc_resource_plan_room_id_aef8a919`：`CREATE INDEX adc_resource_plan_room_id_aef8a919 ON public.adc_resource_plan USING btree (room_id)`。
- `adc_resource_plan_service_id_ca57362a`：`CREATE INDEX adc_resource_plan_service_id_ca57362a ON public.adc_resource_plan USING btree (service_id)`。
- `adc_resource_plan_visit_id_6ba019ea`：`CREATE INDEX adc_resource_plan_visit_id_6ba019ea ON public.adc_resource_plan USING btree (visit_id)`。
- `offer_current_resource_plan`：`CREATE UNIQUE INDEX offer_current_resource_plan ON public.adc_resource_plan USING btree (offer_id) WHERE (is_current AND (offer_id IS NOT NULL))`。
- `visit_current_resource_plan`：`CREATE UNIQUE INDEX visit_current_resource_plan ON public.adc_resource_plan USING btree (visit_id) WHERE (is_current AND (visit_id IS NOT NULL))`。

跨表及历史触发器：

- `plan_business_relation`：`CREATE TRIGGER plan_business_relation BEFORE INSERT OR UPDATE ON public.adc_resource_plan FOR EACH ROW EXECUTE FUNCTION adc_scheduling_relation_guard()`。
- `resource_plan_history`：`CREATE TRIGGER resource_plan_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_resource_plan FOR EACH ROW EXECUTE FUNCTION adc_resource_plan_guard()`。

## adc_resource_policy

模型：`scheduling.ResourcePolicy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | UK / FK | 否 | `adc_clinic.id` |
| state | character varying(12) | — | 否 | — |
| revision | integer | — | 否 | — |
| activated_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_resource_policy_clinic_id_39eede4c_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_resource_policy_clinic_id_key`：`UNIQUE (clinic_id)`。
- `adc_resource_policy_pkey`：`PRIMARY KEY (id)`。
- `adc_resource_policy_revision_check`：`CHECK ((revision >= 0))`。

索引（含条件唯一索引）：

- `adc_resource_policy_clinic_id_key`：`CREATE UNIQUE INDEX adc_resource_policy_clinic_id_key ON public.adc_resource_policy USING btree (clinic_id)`。
- `adc_resource_policy_pkey`：`CREATE UNIQUE INDEX adc_resource_policy_pkey ON public.adc_resource_policy USING btree (id)`。

跨表及历史触发器：


## adc_role_assignment

模型：`accounts.RoleAssignment`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| role | character varying(16) | — | 否 | — |
| scope_kind | character varying(16) | — | 否 | — |
| clinic_id | bigint | FK | 是 | `adc_clinic.id` |
| is_active | boolean | — | 否 | — |
| can_verify_patient_relationships | boolean | — | 否 | — |
| can_verify_medical_proxy_identity | boolean | — | 否 | — |
| can_verify_record_copies | boolean | — | 否 | — |

数据库约束：

- `adc_role_assignment_clinic_id_06c108de_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_role_assignment_pkey`：`PRIMARY KEY (id)`。
- `adc_role_assignment_user_id_49685fe0_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `copy_frontdesk_duty`：`CHECK (((NOT can_verify_record_copies) OR ((clinic_id IS NOT NULL) AND ((role)::text = 'FRONT_DESK'::text) AND ((scope_kind)::text = 'CLINIC'::text))))`。
- `identity_reviewer_frontdesk`：`CHECK (((NOT can_verify_patient_relationships) OR ((clinic_id IS NOT NULL) AND ((role)::text = 'FRONT_DESK'::text) AND ((scope_kind)::text = 'CLINIC'::text))))`。
- `medical_proxy_frontdesk_duty`：`CHECK (((NOT can_verify_medical_proxy_identity) OR ((clinic_id IS NOT NULL) AND ((role)::text = 'FRONT_DESK'::text) AND ((scope_kind)::text = 'CLINIC'::text))))`。
- `role_scope_valid`：`CHECK ((((clinic_id IS NOT NULL) AND ((role)::text = ANY ((ARRAY['FRONT_DESK'::character varying, 'MANAGER'::character varying, 'PHARMACIST'::character varying, 'NURSE'::character varying])::text[])) AND ((scope_kind)::text = 'CLINIC'::text)) OR ((clinic_id IS NULL) AND ((role)::text = 'DENTIST'::text) AND ((scope_kind)::text = 'SELF_DENTIST'::text)) OR ((clinic_id IS NULL) AND ((role)::text = ANY ((ARRAY['HQ'::character varying, 'FINANCE'::character varying])::text[])) AND ((scope_kind)::text = 'CHAIN'::text)) OR ((clinic_id IS NULL) AND ((role)::text = 'SYSADMIN'::text) AND ((scope_kind)::text = 'TECHNICAL'::text))))`。

索引（含条件唯一索引）：

- `adc_role_assignment_clinic_id_06c108de`：`CREATE INDEX adc_role_assignment_clinic_id_06c108de ON public.adc_role_assignment USING btree (clinic_id)`。
- `adc_role_assignment_pkey`：`CREATE UNIQUE INDEX adc_role_assignment_pkey ON public.adc_role_assignment USING btree (id)`。
- `adc_role_assignment_user_id_49685fe0`：`CREATE INDEX adc_role_assignment_user_id_49685fe0 ON public.adc_role_assignment USING btree (user_id)`。
- `role_clinic_unique`：`CREATE UNIQUE INDEX role_clinic_unique ON public.adc_role_assignment USING btree (user_id, role, scope_kind, clinic_id) WHERE (clinic_id IS NOT NULL)`。
- `role_noclinic_unique`：`CREATE UNIQUE INDEX role_noclinic_unique ON public.adc_role_assignment USING btree (user_id, role, scope_kind) WHERE (clinic_id IS NULL)`。

跨表及历史触发器：


## adc_schedule_plan

模型：`coordination.SchedulePlan`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| suggestions | jsonb | — | 否 | — |
| metadata | jsonb | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| published_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `adc_schedule_plan_clinic_id_edac77fb_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_schedule_plan_created_by_id_c94552ee_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_schedule_plan_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_schedule_plan_clinic_id_edac77fb`：`CREATE INDEX adc_schedule_plan_clinic_id_edac77fb ON public.adc_schedule_plan USING btree (clinic_id)`。
- `adc_schedule_plan_created_by_id_c94552ee`：`CREATE INDEX adc_schedule_plan_created_by_id_c94552ee ON public.adc_schedule_plan USING btree (created_by_id)`。
- `adc_schedule_plan_pkey`：`CREATE UNIQUE INDEX adc_schedule_plan_pkey ON public.adc_schedule_plan USING btree (id)`。

跨表及历史触发器：


## adc_sensitive_read_event

模型：`clinical.SensitiveReadEvent`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| role | character varying(16) | — | 否 | — |
| object_kind | character varying(24) | — | 否 | — |
| object_id | bigint | — | 是 | — |
| purpose | character varying(24) | — | 否 | — |
| outcome | character varying(8) | — | 否 | — |
| trace_id | character varying(32) | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_sensitive_read_event_actor_id_d9577d9e_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_sensitive_read_event_object_id_check`：`CHECK ((object_id >= 0))`。
- `adc_sensitive_read_event_pkey`：`PRIMARY KEY (id)`。
- `sensitive_outcome_valid`：`CHECK (((outcome)::text = ANY ((ARRAY['ALLOW'::character varying, 'DENY'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_sensitive_read_event_actor_id_d9577d9e`：`CREATE INDEX adc_sensitive_read_event_actor_id_d9577d9e ON public.adc_sensitive_read_event USING btree (actor_id)`。
- `adc_sensitive_read_event_pkey`：`CREATE UNIQUE INDEX adc_sensitive_read_event_pkey ON public.adc_sensitive_read_event USING btree (id)`。
- `sensitive_actor_time`：`CREATE INDEX sensitive_actor_time ON public.adc_sensitive_read_event USING btree (actor_id, created_at)`。

跨表及历史触发器：

- `clinical_sensitive_read_history`：`CREATE TRIGGER clinical_sensitive_read_history BEFORE DELETE OR UPDATE ON public.adc_sensitive_read_event FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_service_presentation

模型：`scheduling.ServicePresentation`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| service_id | bigint | UK / FK | 否 | `adc_booking_service.id` |
| category | character varying(24) | — | 否 | — |
| title | character varying(100) | — | 否 | — |
| summary | character varying(240) | — | 否 | — |
| suitable_for | text | — | 否 | — |
| visit_content | text | — | 否 | — |
| limitations | text | — | 否 | — |
| preparation | text | — | 否 | — |
| fee_mode | character varying(12) | — | 否 | — |
| fee_amount | numeric(12,2) | — | 是 | — |
| fee_note | text | — | 否 | — |
| is_published | boolean | — | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_service_presenta_service_id_356fed37_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_service_presentation_pkey`：`PRIMARY KEY (id)`。
- `adc_service_presentation_service_id_key`：`UNIQUE (service_id)`。
- `service_presentation_fee_valid`：`CHECK ((((fee_amount IS NULL) AND ((fee_mode)::text = 'ASSESSED'::text)) OR ((fee_amount >= (0)::numeric) AND (fee_amount IS NOT NULL) AND ((fee_mode)::text = ANY ((ARRAY['FIXED'::character varying, 'FROM'::character varying])::text[])))))`。

索引（含条件唯一索引）：

- `adc_service_presentation_pkey`：`CREATE UNIQUE INDEX adc_service_presentation_pkey ON public.adc_service_presentation USING btree (id)`。
- `adc_service_presentation_service_id_key`：`CREATE UNIQUE INDEX adc_service_presentation_service_id_key ON public.adc_service_presentation USING btree (service_id)`。

跨表及历史触发器：


## adc_service_requirement

模型：`scheduling.ServiceRequirement`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| service_id | bigint | FK | 否 | `adc_booking_service.id` |
| category | character varying(16) | — | 否 | — |
| quantity | smallint | — | 否 | — |

数据库约束：

- `adc_service_requirem_service_id_8a7429d0_fk_adc_booki`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_service_requirement_pkey`：`PRIMARY KEY (id)`。
- `adc_service_requirement_quantity_check`：`CHECK ((quantity >= 0))`。
- `requirement_quantity_valid`：`CHECK (((quantity >= 1) AND (quantity <= 8)))`。
- `service_category_unique`：`UNIQUE (service_id, category)`。

索引（含条件唯一索引）：

- `adc_service_requirement_pkey`：`CREATE UNIQUE INDEX adc_service_requirement_pkey ON public.adc_service_requirement USING btree (id)`。
- `adc_service_requirement_service_id_8a7429d0`：`CREATE INDEX adc_service_requirement_service_id_8a7429d0 ON public.adc_service_requirement USING btree (service_id)`。
- `service_category_unique`：`CREATE UNIQUE INDEX service_category_unique ON public.adc_service_requirement USING btree (service_id, category)`。

跨表及历史触发器：


## adc_shared_cache

模型：`adc_core.SharedCacheEntry`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| cache_key | character varying(255) | PK | 否 | — |
| value | text | — | 否 | — |
| expires | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_shared_cache_pkey`：`PRIMARY KEY (cache_key)`。

索引（含条件唯一索引）：

- `adc_shared_cache_expires_idx`：`CREATE INDEX adc_shared_cache_expires_idx ON public.adc_shared_cache USING btree (expires)`。
- `adc_shared_cache_pkey`：`CREATE UNIQUE INDEX adc_shared_cache_pkey ON public.adc_shared_cache USING btree (cache_key)`。

跨表及历史触发器：


## adc_sms_challenge

模型：`accounts.SmsChallenge`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | uuid | PK | 否 | — |
| phone | character varying(16) | — | 否 | — |
| purpose | character varying(8) | — | 否 | — |
| user_id | bigint | FK | 是 | `adc_user.id` |
| provider | character varying(16) | — | 否 | — |
| session_digest | character varying(64) | — | 否 | — |
| ip_digest | character varying(64) | — | 否 | — |
| code_digest | character varying(64) | — | 否 | — |
| provider_reference | character varying(512) | — | 否 | — |
| state | character varying(8) | — | 否 | — |
| attempts | smallint | — | 否 | — |
| expires_at | timestamp with time zone | — | 否 | — |
| consumed_at | timestamp with time zone | — | 是 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_sms_challenge_attempts_check`：`CHECK ((attempts >= 0))`。
- `adc_sms_challenge_pkey`：`PRIMARY KEY (id)`。
- `adc_sms_challenge_user_id_3c51cd3c_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `sms_attempt_limit`：`CHECK ((attempts <= 5))`。
- `sms_known_provider`：`CHECK (((provider)::text = ANY ((ARRAY['tencent'::character varying, 'demo'::character varying, 'cloudbase'::character varying])::text[])))`。
- `sms_purpose_owner`：`CHECK (((((purpose)::text = 'LOGIN'::text) AND (user_id IS NULL)) OR (((purpose)::text = 'BIND'::text) AND (user_id IS NOT NULL))))`。

索引（含条件唯一索引）：

- `adc_sms_challenge_pkey`：`CREATE UNIQUE INDEX adc_sms_challenge_pkey ON public.adc_sms_challenge USING btree (id)`。
- `adc_sms_challenge_user_id_3c51cd3c`：`CREATE INDEX adc_sms_challenge_user_id_3c51cd3c ON public.adc_sms_challenge USING btree (user_id)`。
- `sms_ip_created`：`CREATE INDEX sms_ip_created ON public.adc_sms_challenge USING btree (ip_digest, created_at)`。
- `sms_phone_created`：`CREATE INDEX sms_phone_created ON public.adc_sms_challenge USING btree (phone, created_at)`。

跨表及历史触发器：


## adc_statement_batch

模型：`finance.StatementBatch`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| storage_key | character varying(255) | — | 否 | — |
| storage_sha256 | character varying(64) | — | 否 | — |
| storage_size | bigint | — | 是 | — |
| account_id | bigint | FK | 否 | `adc_payment_account.id` |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| source_bytes | bytea | — | 否 | — |
| digest | character varying(64) | — | 否 | — |
| parser_version | character varying(12) | — | 否 | — |
| normalized_rows | jsonb | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| operation_id | uuid | UK | 是 | — |
| imported_at | timestamp with time zone | — | 是 | — |
| new_count | integer | — | 否 | — |
| skipped_count | integer | — | 否 | — |

数据库约束：

- `adc_statement_batch_account_id_1534d446_fk_adc_payme`：`FOREIGN KEY (account_id) REFERENCES adc_payment_account(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_batch_created_by_id_adcce174_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_batch_new_count_check`：`CHECK ((new_count >= 0))`。
- `adc_statement_batch_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_statement_batch_pkey`：`PRIMARY KEY (id)`。
- `adc_statement_batch_skipped_count_check`：`CHECK ((skipped_count >= 0))`。
- `adc_statement_batch_storage_size_check`：`CHECK ((storage_size >= 0))`。
- `statement_batch_state_valid`：`CHECK ((((imported_at IS NULL) AND (new_count = 0) AND (operation_id IS NULL) AND (skipped_count = 0) AND ((state)::text = 'DRAFT'::text)) OR ((imported_at IS NOT NULL) AND (operation_id IS NOT NULL) AND ((state)::text = 'IMPORTED'::text))))`。
- `statement_import_complete`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_statement_batch_account_id_1534d446`：`CREATE INDEX adc_statement_batch_account_id_1534d446 ON public.adc_statement_batch USING btree (account_id)`。
- `adc_statement_batch_created_by_id_adcce174`：`CREATE INDEX adc_statement_batch_created_by_id_adcce174 ON public.adc_statement_batch USING btree (created_by_id)`。
- `adc_statement_batch_operation_id_key`：`CREATE UNIQUE INDEX adc_statement_batch_operation_id_key ON public.adc_statement_batch USING btree (operation_id)`。
- `adc_statement_batch_pkey`：`CREATE UNIQUE INDEX adc_statement_batch_pkey ON public.adc_statement_batch USING btree (id)`。

跨表及历史触发器：

- `statement_batch_history`：`CREATE TRIGGER statement_batch_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_statement_batch FOR EACH ROW EXECUTE FUNCTION adc_financial_evidence_guard()`。
- `statement_import_complete`：`CREATE CONSTRAINT TRIGGER statement_import_complete AFTER INSERT OR UPDATE ON public.adc_statement_batch DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_evidence_commit_guard()`。

## adc_statement_line

模型：`finance.StatementLine`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| batch_id | bigint | FK | 否 | `adc_statement_batch.id` |
| account_id | bigint | FK | 否 | `adc_payment_account.id` |
| transaction_id | character varying(80) | — | 否 | — |
| booked_on | date | — | 否 | — |
| direction | character varying(3) | — | 否 | — |
| amount | numeric(16,2) | — | 否 | — |
| currency | character varying(3) | — | 否 | — |
| reference | character varying(80) | — | 否 | — |

数据库约束：

- `adc_statement_line_account_id_dc681515_fk_adc_payme`：`FOREIGN KEY (account_id) REFERENCES adc_payment_account(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_line_batch_id_8050226e_fk_adc_statement_batch_id`：`FOREIGN KEY (batch_id) REFERENCES adc_statement_batch(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_line_pkey`：`PRIMARY KEY (id)`。
- `statement_direction_valid`：`CHECK (((direction)::text = ANY ((ARRAY['IN'::character varying, 'OUT'::character varying])::text[])))`。
- `statement_positive_amount`：`CHECK ((amount > (0)::numeric))`。
- `statement_transaction_unique`：`UNIQUE (account_id, transaction_id)`。

索引（含条件唯一索引）：

- `adc_statement_line_account_id_dc681515`：`CREATE INDEX adc_statement_line_account_id_dc681515 ON public.adc_statement_line USING btree (account_id)`。
- `adc_statement_line_batch_id_8050226e`：`CREATE INDEX adc_statement_line_batch_id_8050226e ON public.adc_statement_line USING btree (batch_id)`。
- `adc_statement_line_pkey`：`CREATE UNIQUE INDEX adc_statement_line_pkey ON public.adc_statement_line USING btree (id)`。
- `statement_reference_idx`：`CREATE INDEX statement_reference_idx ON public.adc_statement_line USING btree (account_id, reference)`。
- `statement_transaction_unique`：`CREATE UNIQUE INDEX statement_transaction_unique ON public.adc_statement_line USING btree (account_id, transaction_id)`。

跨表及历史触发器：

- `statement_line_history`：`CREATE TRIGGER statement_line_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_statement_line FOR EACH ROW EXECUTE FUNCTION adc_financial_evidence_guard()`。

## adc_statement_use

模型：`finance.StatementUse`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| line_id | bigint | FK | 否 | `adc_statement_line.id` |
| cash_match_id | bigint | UK / FK | 是 | `adc_reconciliation_match.id` |
| fund_transfer_id | bigint | UK / FK | 是 | `adc_fund_transfer.id` |
| state | character varying(8) | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |
| released_at | timestamp with time zone | — | 是 | — |
| derived_from_existing | boolean | — | 否 | — |

数据库约束：

- `adc_statement_use_cash_match_id_e6cf3f01_fk_adc_recon`：`FOREIGN KEY (cash_match_id) REFERENCES adc_reconciliation_match(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_use_cash_match_id_key`：`UNIQUE (cash_match_id)`。
- `adc_statement_use_fund_transfer_id_b2238652_fk_adc_fund_`：`FOREIGN KEY (fund_transfer_id) REFERENCES adc_fund_transfer(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_use_fund_transfer_id_key`：`UNIQUE (fund_transfer_id)`。
- `adc_statement_use_line_id_8cc06ea0_fk_adc_statement_line_id`：`FOREIGN KEY (line_id) REFERENCES adc_statement_line(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_statement_use_pkey`：`PRIMARY KEY (id)`。
- `statement_use_exact_owner`：`CHECK ((((cash_match_id IS NOT NULL) AND (fund_transfer_id IS NULL)) OR ((cash_match_id IS NULL) AND (fund_transfer_id IS NOT NULL))))`。
- `statement_use_state`：`CHECK ((((released_at IS NULL) AND ((state)::text = 'ACTIVE'::text)) OR ((released_at IS NOT NULL) AND ((state)::text = 'RELEASED'::text))))`。

索引（含条件唯一索引）：

- `adc_statement_use_cash_match_id_key`：`CREATE UNIQUE INDEX adc_statement_use_cash_match_id_key ON public.adc_statement_use USING btree (cash_match_id)`。
- `adc_statement_use_fund_transfer_id_key`：`CREATE UNIQUE INDEX adc_statement_use_fund_transfer_id_key ON public.adc_statement_use USING btree (fund_transfer_id)`。
- `adc_statement_use_line_id_8cc06ea0`：`CREATE INDEX adc_statement_use_line_id_8cc06ea0 ON public.adc_statement_use USING btree (line_id)`。
- `adc_statement_use_pkey`：`CREATE UNIQUE INDEX adc_statement_use_pkey ON public.adc_statement_use USING btree (id)`。
- `statement_one_active_use`：`CREATE UNIQUE INDEX statement_one_active_use ON public.adc_statement_use USING btree (line_id) WHERE ((state)::text = 'ACTIVE'::text)`。

跨表及历史触发器：

- `statement_use_history`：`CREATE TRIGGER statement_use_history BEFORE INSERT OR DELETE OR UPDATE ON public.adc_statement_use FOR EACH ROW EXECUTE FUNCTION adc_guard_statement_use()`。

## adc_sterile_hold

模型：`supplies.SterileHold`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| pack_id | bigint | UK / FK | 否 | `adc_sterile_pack.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_nursing_duty.id` |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_sterile_hold_actor_id_f32207ad_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_sterile_hold_duty_id_e675233e_fk_adc_nursing_duty_id`：`FOREIGN KEY (duty_id) REFERENCES adc_nursing_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_sterile_hold_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_sterile_hold_pack_id_c8320311_fk_adc_sterile_pack_id`：`FOREIGN KEY (pack_id) REFERENCES adc_sterile_pack(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_sterile_hold_pack_id_key`：`UNIQUE (pack_id)`。
- `adc_sterile_hold_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_sterile_hold_actor_id_f32207ad`：`CREATE INDEX adc_sterile_hold_actor_id_f32207ad ON public.adc_sterile_hold USING btree (actor_id)`。
- `adc_sterile_hold_duty_id_e675233e`：`CREATE INDEX adc_sterile_hold_duty_id_e675233e ON public.adc_sterile_hold USING btree (duty_id)`。
- `adc_sterile_hold_operation_id_key`：`CREATE UNIQUE INDEX adc_sterile_hold_operation_id_key ON public.adc_sterile_hold USING btree (operation_id)`。
- `adc_sterile_hold_pack_id_key`：`CREATE UNIQUE INDEX adc_sterile_hold_pack_id_key ON public.adc_sterile_hold USING btree (pack_id)`。
- `adc_sterile_hold_pkey`：`CREATE UNIQUE INDEX adc_sterile_hold_pkey ON public.adc_sterile_hold USING btree (id)`。

跨表及历史触发器：

- `sterile_hold_retained`：`CREATE TRIGGER sterile_hold_retained BEFORE DELETE OR UPDATE ON public.adc_sterile_hold FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `sterile_hold_scope`：`CREATE TRIGGER sterile_hold_scope BEFORE INSERT ON public.adc_sterile_hold FOR EACH ROW EXECUTE FUNCTION adc_guard_sterile_pack()`。

## adc_sterile_pack

模型：`supplies.SterilePack`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| code | character varying(60) | — | 否 | — |
| process_reference | character varying(120) | — | 否 | — |
| processed_at | timestamp with time zone | — | 否 | — |
| valid_until | timestamp with time zone | — | 否 | — |
| released_by_id | bigint | FK | 否 | `adc_user.id` |
| duty_id | bigint | FK | 否 | `adc_nursing_duty.id` |
| operation_id | uuid | UK | 否 | — |
| released_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_sterile_pack_clinic_id_54c1e059_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_sterile_pack_duty_id_acef8b70_fk_adc_nursing_duty_id`：`FOREIGN KEY (duty_id) REFERENCES adc_nursing_duty(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_sterile_pack_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_sterile_pack_pkey`：`PRIMARY KEY (id)`。
- `adc_sterile_pack_released_by_id_fca85efe_fk_adc_user_id`：`FOREIGN KEY (released_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `sterile_pack_clinic_code_unique`：`UNIQUE (clinic_id, code)`。
- `sterile_pack_release_times`：`CHECK (((processed_at <= released_at) AND (valid_until > released_at)))`。

索引（含条件唯一索引）：

- `adc_sterile_pack_clinic_id_54c1e059`：`CREATE INDEX adc_sterile_pack_clinic_id_54c1e059 ON public.adc_sterile_pack USING btree (clinic_id)`。
- `adc_sterile_pack_duty_id_acef8b70`：`CREATE INDEX adc_sterile_pack_duty_id_acef8b70 ON public.adc_sterile_pack USING btree (duty_id)`。
- `adc_sterile_pack_operation_id_key`：`CREATE UNIQUE INDEX adc_sterile_pack_operation_id_key ON public.adc_sterile_pack USING btree (operation_id)`。
- `adc_sterile_pack_pkey`：`CREATE UNIQUE INDEX adc_sterile_pack_pkey ON public.adc_sterile_pack USING btree (id)`。
- `adc_sterile_pack_released_by_id_fca85efe`：`CREATE INDEX adc_sterile_pack_released_by_id_fca85efe ON public.adc_sterile_pack USING btree (released_by_id)`。
- `sterile_pack_clinic_code_unique`：`CREATE UNIQUE INDEX sterile_pack_clinic_code_unique ON public.adc_sterile_pack USING btree (clinic_id, code)`。

跨表及历史触发器：

- `sterile_pack_retained`：`CREATE TRIGGER sterile_pack_retained BEFORE DELETE OR UPDATE ON public.adc_sterile_pack FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `sterile_pack_scope`：`CREATE TRIGGER sterile_pack_scope BEFORE INSERT ON public.adc_sterile_pack FOR EACH ROW EXECUTE FUNCTION adc_guard_sterile_pack()`。

## adc_stock_item

模型：`supplies.StockItem`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| prescription_item_id | bigint | UK / FK | 是 | `adc_prescription_catalogue_item.id` |
| kind | character varying(8) | — | 否 | — |
| code | character varying(30) | — | 否 | — |
| name | character varying(100) | — | 否 | — |
| unit | character varying(16) | — | 否 | — |

数据库约束：

- `adc_stock_item_clinic_id_76cd79e1_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_item_pkey`：`PRIMARY KEY (id)`。
- `adc_stock_item_prescription_item_id_e0b4bf8d_fk_adc_presc`：`FOREIGN KEY (prescription_item_id) REFERENCES adc_prescription_catalogue_item(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_item_prescription_item_id_key`：`UNIQUE (prescription_item_id)`。
- `stock_item_clinic_code_unique`：`UNIQUE (clinic_id, code)`。
- `stock_item_source`：`CHECK (((((kind)::text = 'DRUG'::text) AND (prescription_item_id IS NOT NULL)) OR (((kind)::text = ANY ((ARRAY['MATERIAL'::character varying, 'IMPLANT'::character varying])::text[])) AND (prescription_item_id IS NULL))))`。

索引（含条件唯一索引）：

- `adc_stock_item_clinic_id_76cd79e1`：`CREATE INDEX adc_stock_item_clinic_id_76cd79e1 ON public.adc_stock_item USING btree (clinic_id)`。
- `adc_stock_item_pkey`：`CREATE UNIQUE INDEX adc_stock_item_pkey ON public.adc_stock_item USING btree (id)`。
- `adc_stock_item_prescription_item_id_key`：`CREATE UNIQUE INDEX adc_stock_item_prescription_item_id_key ON public.adc_stock_item USING btree (prescription_item_id)`。
- `stock_item_clinic_code_unique`：`CREATE UNIQUE INDEX stock_item_clinic_code_unique ON public.adc_stock_item USING btree (clinic_id, code)`。

跨表及历史触发器：

- `stock_item_retained`：`CREATE TRIGGER stock_item_retained BEFORE DELETE OR UPDATE ON public.adc_stock_item FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `stock_item_scope`：`CREATE TRIGGER stock_item_scope BEFORE INSERT ON public.adc_stock_item FOR EACH ROW EXECUTE FUNCTION adc_guard_stock_item()`。

## adc_stock_item_availability

模型：`supplies.StockItemAvailability`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| item_id | bigint | UK / FK | 否 | `adc_stock_item.id` |
| is_active | boolean | — | 否 | — |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_stock_item_avail_item_id_326b7ef9_fk_adc_stock`：`FOREIGN KEY (item_id) REFERENCES adc_stock_item(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_item_availability_item_id_key`：`UNIQUE (item_id)`。
- `adc_stock_item_availability_pkey`：`PRIMARY KEY (id)`。
- `adc_stock_item_availability_revision_check`：`CHECK ((revision >= 0))`。
- `stock_item_availability_revision`：`CHECK ((revision >= 1))`。

索引（含条件唯一索引）：

- `adc_stock_item_availability_item_id_key`：`CREATE UNIQUE INDEX adc_stock_item_availability_item_id_key ON public.adc_stock_item_availability USING btree (item_id)`。
- `adc_stock_item_availability_pkey`：`CREATE UNIQUE INDEX adc_stock_item_availability_pkey ON public.adc_stock_item_availability USING btree (id)`。

跨表及历史触发器：

- `stock_item_availability_retained`：`CREATE TRIGGER stock_item_availability_retained BEFORE DELETE OR UPDATE ON public.adc_stock_item_availability FOR EACH ROW EXECUTE FUNCTION adc_keep_stock_item_availability()`。

## adc_stock_lot

模型：`supplies.StockLot`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| item_id | bigint | FK | 否 | `adc_stock_item.id` |
| code | character varying(60) | — | 否 | — |
| expires_on | date | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_stock_lot_item_id_8cc28284_fk_adc_stock_item_id`：`FOREIGN KEY (item_id) REFERENCES adc_stock_item(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_lot_pkey`：`PRIMARY KEY (id)`。
- `stock_lot_code_required`：`CHECK ((NOT ((code)::text = ''::text)))`。
- `stock_lot_item_code_unique`：`UNIQUE (item_id, code)`。

索引（含条件唯一索引）：

- `adc_stock_lot_item_id_8cc28284`：`CREATE INDEX adc_stock_lot_item_id_8cc28284 ON public.adc_stock_lot USING btree (item_id)`。
- `adc_stock_lot_pkey`：`CREATE UNIQUE INDEX adc_stock_lot_pkey ON public.adc_stock_lot USING btree (id)`。
- `stock_lot_item_code_unique`：`CREATE UNIQUE INDEX stock_lot_item_code_unique ON public.adc_stock_lot USING btree (item_id, code)`。

跨表及历史触发器：

- `stock_lot_retained`：`CREATE TRIGGER stock_lot_retained BEFORE DELETE OR UPDATE ON public.adc_stock_lot FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_stock_movement

模型：`supplies.StockMovement`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| lot_id | bigint | FK | 否 | `adc_stock_lot.id` |
| kind | character varying(12) | — | 否 | — |
| quantity | integer | — | 否 | — |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| dispense_id | bigint | UK / FK | 是 | `adc_dispense_movement.id` |
| execution_id | bigint | UK / FK | 是 | `adc_nursing_execution.id` |
| reverses_id | bigint | UK / FK | 是 | `adc_stock_movement.id` |
| reference | character varying(120) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_stock_movement_actor_id_ff7765b8_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_movement_dispense_id_b7b3f9ad_fk_adc_dispe`：`FOREIGN KEY (dispense_id) REFERENCES adc_dispense_movement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_movement_dispense_id_key`：`UNIQUE (dispense_id)`。
- `adc_stock_movement_execution_id_7b1a11bb_fk_adc_nursi`：`FOREIGN KEY (execution_id) REFERENCES adc_nursing_execution(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_movement_execution_id_key`：`UNIQUE (execution_id)`。
- `adc_stock_movement_lot_id_507475e2_fk_adc_stock_lot_id`：`FOREIGN KEY (lot_id) REFERENCES adc_stock_lot(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_movement_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_stock_movement_pkey`：`PRIMARY KEY (id)`。
- `adc_stock_movement_quantity_check`：`CHECK ((quantity >= 0))`。
- `adc_stock_movement_reverses_id_34307f0d_fk_adc_stock`：`FOREIGN KEY (reverses_id) REFERENCES adc_stock_movement(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_movement_reverses_id_key`：`UNIQUE (reverses_id)`。
- `stock_movement_source`：`CHECK ((((dispense_id IS NOT NULL) AND (execution_id IS NULL) AND ((kind)::text = ANY ((ARRAY['ISSUE'::character varying, 'QUARANTINE'::character varying])::text[])) AND (reverses_id IS NULL)) OR ((dispense_id IS NULL) AND (execution_id IS NOT NULL) AND ((kind)::text = 'USE'::text) AND (reverses_id IS NULL)) OR ((dispense_id IS NULL) AND (execution_id IS NULL) AND ((kind)::text = ANY ((ARRAY['REVERSE_IN'::character varying, 'REVERSE_OUT'::character varying])::text[])) AND (reverses_id IS NOT NULL)) OR ((dispense_id IS NULL) AND (execution_id IS NULL) AND ((kind)::text = ANY ((ARRAY['RECEIPT'::character varying, 'WASTE'::character varying])::text[])) AND (reverses_id IS NULL))))`。
- `stock_movement_values`：`CHECK (((quantity >= 1) AND (quantity <= 1000000) AND (NOT ((reason)::text = ''::text))))`。

索引（含条件唯一索引）：

- `adc_stock_movement_actor_id_ff7765b8`：`CREATE INDEX adc_stock_movement_actor_id_ff7765b8 ON public.adc_stock_movement USING btree (actor_id)`。
- `adc_stock_movement_dispense_id_key`：`CREATE UNIQUE INDEX adc_stock_movement_dispense_id_key ON public.adc_stock_movement USING btree (dispense_id)`。
- `adc_stock_movement_execution_id_key`：`CREATE UNIQUE INDEX adc_stock_movement_execution_id_key ON public.adc_stock_movement USING btree (execution_id)`。
- `adc_stock_movement_lot_id_507475e2`：`CREATE INDEX adc_stock_movement_lot_id_507475e2 ON public.adc_stock_movement USING btree (lot_id)`。
- `adc_stock_movement_operation_id_key`：`CREATE UNIQUE INDEX adc_stock_movement_operation_id_key ON public.adc_stock_movement USING btree (operation_id)`。
- `adc_stock_movement_pkey`：`CREATE UNIQUE INDEX adc_stock_movement_pkey ON public.adc_stock_movement USING btree (id)`。
- `adc_stock_movement_reverses_id_key`：`CREATE UNIQUE INDEX adc_stock_movement_reverses_id_key ON public.adc_stock_movement USING btree (reverses_id)`。
- `stock_lot_receipt_reference_unique`：`CREATE UNIQUE INDEX stock_lot_receipt_reference_unique ON public.adc_stock_movement USING btree (lot_id, reference) WHERE ((kind)::text = 'RECEIPT'::text)`。

跨表及历史触发器：

- `stock_movement_retained`：`CREATE TRIGGER stock_movement_retained BEFORE DELETE OR UPDATE ON public.adc_stock_movement FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `stock_movement_scope`：`CREATE TRIGGER stock_movement_scope BEFORE INSERT ON public.adc_stock_movement FOR EACH ROW EXECUTE FUNCTION adc_guard_stock_movement()`。

## adc_stock_recall

模型：`supplies.StockRecall`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| lot_id | bigint | UK / FK | 否 | `adc_stock_lot.id` |
| actor_id | bigint | FK | 否 | `adc_user.id` |
| reference | character varying(120) | — | 否 | — |
| reason | character varying(500) | — | 否 | — |
| operation_id | uuid | UK | 否 | — |
| recorded_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_stock_recall_actor_id_d818e0ed_fk_adc_user_id`：`FOREIGN KEY (actor_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_recall_lot_id_23863b0b_fk_adc_stock_lot_id`：`FOREIGN KEY (lot_id) REFERENCES adc_stock_lot(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_stock_recall_lot_id_key`：`UNIQUE (lot_id)`。
- `adc_stock_recall_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_stock_recall_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_stock_recall_actor_id_d818e0ed`：`CREATE INDEX adc_stock_recall_actor_id_d818e0ed ON public.adc_stock_recall USING btree (actor_id)`。
- `adc_stock_recall_lot_id_key`：`CREATE UNIQUE INDEX adc_stock_recall_lot_id_key ON public.adc_stock_recall USING btree (lot_id)`。
- `adc_stock_recall_operation_id_key`：`CREATE UNIQUE INDEX adc_stock_recall_operation_id_key ON public.adc_stock_recall USING btree (operation_id)`。
- `adc_stock_recall_pkey`：`CREATE UNIQUE INDEX adc_stock_recall_pkey ON public.adc_stock_recall USING btree (id)`。

跨表及历史触发器：

- `stock_recall_retained`：`CREATE TRIGGER stock_recall_retained BEFORE DELETE OR UPDATE ON public.adc_stock_recall FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。
- `stock_recall_scope`：`CREATE TRIGGER stock_recall_scope BEFORE INSERT ON public.adc_stock_recall FOR EACH ROW EXECUTE FUNCTION adc_guard_stock_recall()`。

## adc_tooth_finding

模型：`clinical.ToothFinding`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| line_no | smallint | — | 否 | — |
| tooth | smallint | — | 否 | — |
| surface | character varying(6) | — | 否 | — |
| kind | character varying(16) | — | 否 | — |
| detail | character varying(1000) | — | 否 | — |

数据库约束：

- `adc_tooth_finding_line_no_check`：`CHECK ((line_no >= 0))`。
- `adc_tooth_finding_pkey`：`PRIMARY KEY (id)`。
- `adc_tooth_finding_record_id_60a2ac23_fk_adc_clini`：`FOREIGN KEY (record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_tooth_finding_tooth_check`：`CHECK ((tooth >= 0))`。
- `clinical_finding_kind_valid`：`CHECK (((kind)::text = ANY ((ARRAY['OBSERVATION'::character varying, 'MISSING'::character varying, 'EXISTING_WORK'::character varying, 'OTHER'::character varying])::text[])))`。
- `clinical_finding_line_positive`：`CHECK ((line_no >= 1))`。
- `clinical_finding_line_unique`：`UNIQUE (record_id, line_no)`。
- `clinical_finding_location_unique`：`UNIQUE (record_id, tooth, surface, kind)`。
- `clinical_finding_tooth_valid`：`CHECK ((tooth = ANY (ARRAY[11, 12, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24, 25, 26, 27, 28, 31, 32, 33, 34, 35, 36, 37, 38, 41, 42, 43, 44, 45, 46, 47, 48, 51, 52, 53, 54, 55, 61, 62, 63, 64, 65, 71, 72, 73, 74, 75, 81, 82, 83, 84, 85])))`。
- `clinical_missing_whole_tooth`：`CHECK (((NOT ((kind)::text = 'MISSING'::text)) OR ((surface)::text = ''::text)))`。

索引（含条件唯一索引）：

- `adc_tooth_finding_pkey`：`CREATE UNIQUE INDEX adc_tooth_finding_pkey ON public.adc_tooth_finding USING btree (id)`。
- `adc_tooth_finding_record_id_60a2ac23`：`CREATE INDEX adc_tooth_finding_record_id_60a2ac23 ON public.adc_tooth_finding USING btree (record_id)`。
- `clinical_finding_line_unique`：`CREATE UNIQUE INDEX clinical_finding_line_unique ON public.adc_tooth_finding USING btree (record_id, line_no)`。
- `clinical_finding_location_unique`：`CREATE UNIQUE INDEX clinical_finding_location_unique ON public.adc_tooth_finding USING btree (record_id, tooth, surface, kind)`。

跨表及历史触发器：

- `clinical_tooth_finding_retained`：`CREATE TRIGGER clinical_tooth_finding_retained BEFORE DELETE OR UPDATE ON public.adc_tooth_finding FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_totp_credential

模型：`accounts.TotpCredential`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| user_id | bigint | UK / FK | 否 | `adc_user.id` |
| encrypted_secret | character varying(128) | — | 否 | — |
| is_active | boolean | — | 否 | — |
| last_used_step | bigint | — | 是 | — |
| failure_count | smallint | — | 否 | — |
| failure_window_started_at | timestamp with time zone | — | 是 | — |

数据库约束：

- `account_totp_credential_state`：`CHECK (((is_active AND (NOT ((encrypted_secret)::text = ''::text))) OR (((encrypted_secret)::text = ''::text) AND (NOT is_active) AND (last_used_step IS NULL))))`。
- `adc_totp_credential_failure_count_check`：`CHECK ((failure_count >= 0))`。
- `adc_totp_credential_last_used_step_check`：`CHECK ((last_used_step >= 0))`。
- `adc_totp_credential_pkey`：`PRIMARY KEY (id)`。
- `adc_totp_credential_user_id_d8b305b6_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_totp_credential_user_id_key`：`UNIQUE (user_id)`。

索引（含条件唯一索引）：

- `adc_totp_credential_pkey`：`CREATE UNIQUE INDEX adc_totp_credential_pkey ON public.adc_totp_credential USING btree (id)`。
- `adc_totp_credential_user_id_key`：`CREATE UNIQUE INDEX adc_totp_credential_user_id_key ON public.adc_totp_credential USING btree (user_id)`。

跨表及历史触发器：


## adc_treatment_control_policy

模型：`clinical.TreatmentControlPolicy`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| clinic_id | bigint | UK / FK | 否 | `adc_clinic.id` |
| activated_by_id | bigint | FK | 否 | `adc_user.id` |
| reference | character varying(500) | — | 否 | — |
| activated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_treatment_contro_activated_by_id_8dec4188_fk_adc_user_`：`FOREIGN KEY (activated_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_contro_clinic_id_5a13ee83_fk_adc_clini`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_control_policy_clinic_id_key`：`UNIQUE (clinic_id)`。
- `adc_treatment_control_policy_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_treatment_control_policy_activated_by_id_8dec4188`：`CREATE INDEX adc_treatment_control_policy_activated_by_id_8dec4188 ON public.adc_treatment_control_policy USING btree (activated_by_id)`。
- `adc_treatment_control_policy_clinic_id_key`：`CREATE UNIQUE INDEX adc_treatment_control_policy_clinic_id_key ON public.adc_treatment_control_policy USING btree (clinic_id)`。
- `adc_treatment_control_policy_pkey`：`CREATE UNIQUE INDEX adc_treatment_control_policy_pkey ON public.adc_treatment_control_policy USING btree (id)`。

跨表及历史触发器：

- `treatment_control_retained`：`CREATE TRIGGER treatment_control_retained BEFORE DELETE OR UPDATE ON public.adc_treatment_control_policy FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_treatment_plan

模型：`clinical.TreatmentPlan`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| origin_encounter_id | bigint | FK | 否 | `adc_clinical_encounter.id` |
| opened_by_id | bigint | FK | 否 | `adc_user.id` |
| opened_at | timestamp with time zone | — | 否 | — |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_treatment_plan_opened_by_id_39853e91_fk_adc_user_id`：`FOREIGN KEY (opened_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_plan_origin_encounter_id_56f37766_fk_adc_clini`：`FOREIGN KEY (origin_encounter_id) REFERENCES adc_clinical_encounter(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_plan_pkey`：`PRIMARY KEY (id)`。
- `adc_treatment_plan_revision_check`：`CHECK ((revision >= 0))`。

索引（含条件唯一索引）：

- `adc_treatment_plan_opened_by_id_39853e91`：`CREATE INDEX adc_treatment_plan_opened_by_id_39853e91 ON public.adc_treatment_plan USING btree (opened_by_id)`。
- `adc_treatment_plan_origin_encounter_id_56f37766`：`CREATE INDEX adc_treatment_plan_origin_encounter_id_56f37766 ON public.adc_treatment_plan USING btree (origin_encounter_id)`。
- `adc_treatment_plan_pkey`：`CREATE UNIQUE INDEX adc_treatment_plan_pkey ON public.adc_treatment_plan USING btree (id)`。

跨表及历史触发器：

- `treatment_plan_identity_retained`：`CREATE TRIGGER treatment_plan_identity_retained BEFORE DELETE OR UPDATE ON public.adc_treatment_plan FOR EACH ROW EXECUTE FUNCTION adc_treatment_plan_identity_guard()`。

## adc_treatment_preflight

模型：`clinical.TreatmentPreflight`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| source_record_id | bigint | FK | 否 | `adc_clinical_record_version.id` |
| step_version_id | bigint | FK | 是 | `adc_plan_step_version.id` |
| rule_id | bigint | FK | 否 | `adc_clinical_consent_rule.id` |
| consent_version_id | bigint | FK | 是 | `adc_consent_version.id` |
| consent_decision_id | bigint | FK | 是 | `adc_consent_event.id` |
| proxy_version_id | bigint | FK | 是 | `adc_medical_proxy_version.id` |
| snapshot | jsonb | — | 否 | — |
| communication | character varying(1000) | — | 否 | — |
| checked_by_id | bigint | FK | 否 | `adc_user.id` |
| checked_at | timestamp with time zone | — | 否 | — |
| operation_id | uuid | UK | 否 | — |

数据库约束：

- `adc_treatment_prefli_consent_decision_id_deea2327_fk_adc_conse`：`FOREIGN KEY (consent_decision_id) REFERENCES adc_consent_event(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_prefli_consent_version_id_8ff1c6bc_fk_adc_conse`：`FOREIGN KEY (consent_version_id) REFERENCES adc_consent_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_prefli_proxy_version_id_e8310600_fk_adc_medic`：`FOREIGN KEY (proxy_version_id) REFERENCES adc_medical_proxy_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_prefli_rule_id_84f82f04_fk_adc_clini`：`FOREIGN KEY (rule_id) REFERENCES adc_clinical_consent_rule(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_prefli_source_record_id_fe154aa5_fk_adc_clini`：`FOREIGN KEY (source_record_id) REFERENCES adc_clinical_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_prefli_step_version_id_76b5e525_fk_adc_plan_`：`FOREIGN KEY (step_version_id) REFERENCES adc_plan_step_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_preflight_checked_by_id_7ff84783_fk_adc_user_id`：`FOREIGN KEY (checked_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_preflight_operation_id_key`：`UNIQUE (operation_id)`。
- `adc_treatment_preflight_pkey`：`PRIMARY KEY (id)`。
- `adc_treatment_preflight_visit_id_2eb927a0_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_treatment_preflight_checked_by_id_7ff84783`：`CREATE INDEX adc_treatment_preflight_checked_by_id_7ff84783 ON public.adc_treatment_preflight USING btree (checked_by_id)`。
- `adc_treatment_preflight_consent_decision_id_deea2327`：`CREATE INDEX adc_treatment_preflight_consent_decision_id_deea2327 ON public.adc_treatment_preflight USING btree (consent_decision_id)`。
- `adc_treatment_preflight_consent_version_id_8ff1c6bc`：`CREATE INDEX adc_treatment_preflight_consent_version_id_8ff1c6bc ON public.adc_treatment_preflight USING btree (consent_version_id)`。
- `adc_treatment_preflight_operation_id_key`：`CREATE UNIQUE INDEX adc_treatment_preflight_operation_id_key ON public.adc_treatment_preflight USING btree (operation_id)`。
- `adc_treatment_preflight_pkey`：`CREATE UNIQUE INDEX adc_treatment_preflight_pkey ON public.adc_treatment_preflight USING btree (id)`。
- `adc_treatment_preflight_proxy_version_id_e8310600`：`CREATE INDEX adc_treatment_preflight_proxy_version_id_e8310600 ON public.adc_treatment_preflight USING btree (proxy_version_id)`。
- `adc_treatment_preflight_rule_id_84f82f04`：`CREATE INDEX adc_treatment_preflight_rule_id_84f82f04 ON public.adc_treatment_preflight USING btree (rule_id)`。
- `adc_treatment_preflight_source_record_id_fe154aa5`：`CREATE INDEX adc_treatment_preflight_source_record_id_fe154aa5 ON public.adc_treatment_preflight USING btree (source_record_id)`。
- `adc_treatment_preflight_step_version_id_76b5e525`：`CREATE INDEX adc_treatment_preflight_step_version_id_76b5e525 ON public.adc_treatment_preflight USING btree (step_version_id)`。
- `adc_treatment_preflight_visit_id_2eb927a0`：`CREATE INDEX adc_treatment_preflight_visit_id_2eb927a0 ON public.adc_treatment_preflight USING btree (visit_id)`。

跨表及历史触发器：

- `treatment_preflight_retained`：`CREATE TRIGGER treatment_preflight_retained BEFORE INSERT OR DELETE OR UPDATE ON public.adc_treatment_preflight FOR EACH ROW EXECUTE FUNCTION adc_preflight_guard()`。

## adc_treatment_record

模型：`care.TreatmentRecord`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| record_version_id | bigint | FK | 否 | `adc_visit_record_version.id` |
| line_no | integer | — | 否 | — |
| treatment_type_id | bigint | FK | 否 | `adc_treatment_type.id` |
| name_snapshot | character varying(120) | — | 否 | — |
| unit_snapshot | character varying(120) | — | 否 | — |
| quantity | numeric(12,3) | — | 否 | — |
| unit_price | numeric(12,2) | — | 否 | — |
| line_amount | numeric(16,2) | — | 否 | — |
| confirmed_by_id | bigint | FK | 是 | `adc_user.id` |
| confirmed_at | timestamp with time zone | — | 是 | — |
| price_reason | character varying(500) | — | 否 | — |

数据库约束：

- `adc_treatment_record_confirmed_by_id_c4e5c557_fk_adc_user_id`：`FOREIGN KEY (confirmed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_record_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_record_line_no_check`：`CHECK ((line_no >= 0))`。
- `adc_treatment_record_pkey`：`PRIMARY KEY (id)`。
- `adc_treatment_record_record_version_id_0be3c6b9_fk_adc_visit`：`FOREIGN KEY (record_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_record_treatment_type_id_979e40f2_fk_adc_treat`：`FOREIGN KEY (treatment_type_id) REFERENCES adc_treatment_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `line_amount_exact`：`CHECK ((line_amount = round((quantity * unit_price), 2)))`。
- `line_confirmation_consistent`：`CHECK ((((confirmed_at IS NULL) AND (confirmed_by_id IS NULL)) OR ((confirmed_at IS NOT NULL) AND (confirmed_by_id IS NOT NULL))))`。
- `record_line_unique`：`UNIQUE (record_version_id, line_no)`。
- `record_values_valid`：`CHECK (((line_amount >= (0)::numeric) AND (line_no >= 1) AND (quantity > (0)::numeric) AND (unit_price >= (0)::numeric)))`。
- `zero_price_reason_required`：`CHECK (((unit_price > (0)::numeric) OR (NOT ((price_reason)::text = ''::text))))`。

索引（含条件唯一索引）：

- `adc_treatment_record_confirmed_by_id_c4e5c557`：`CREATE INDEX adc_treatment_record_confirmed_by_id_c4e5c557 ON public.adc_treatment_record USING btree (confirmed_by_id)`。
- `adc_treatment_record_pkey`：`CREATE UNIQUE INDEX adc_treatment_record_pkey ON public.adc_treatment_record USING btree (id)`。
- `adc_treatment_record_record_version_id_0be3c6b9`：`CREATE INDEX adc_treatment_record_record_version_id_0be3c6b9 ON public.adc_treatment_record USING btree (record_version_id)`。
- `adc_treatment_record_treatment_type_id_979e40f2`：`CREATE INDEX adc_treatment_record_treatment_type_id_979e40f2 ON public.adc_treatment_record USING btree (treatment_type_id)`。
- `record_line_unique`：`CREATE UNIQUE INDEX record_line_unique ON public.adc_treatment_record USING btree (record_version_id, line_no)`。

跨表及历史触发器：

- `adc_treatment_record_final_consistency`：`CREATE CONSTRAINT TRIGGER adc_treatment_record_final_consistency AFTER INSERT OR DELETE OR UPDATE ON public.adc_treatment_record DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_visit_final()`。
- `published_line_guard`：`CREATE TRIGGER published_line_guard BEFORE INSERT OR DELETE OR UPDATE ON public.adc_treatment_record FOR EACH ROW EXECUTE FUNCTION adc_protect_published_line()`。

## adc_treatment_room

模型：`scheduling.TreatmentRoom`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| department_id | bigint | FK | 否 | `adc_department.id` |
| code | character varying(40) | — | 否 | — |
| name | character varying(100) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_treatment_room_department_id_ac8fc9cf_fk_adc_department_id`：`FOREIGN KEY (department_id) REFERENCES adc_department(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_room_pkey`：`PRIMARY KEY (id)`。
- `room_department_code`：`UNIQUE (department_id, code)`。

索引（含条件唯一索引）：

- `adc_treatment_room_department_id_ac8fc9cf`：`CREATE INDEX adc_treatment_room_department_id_ac8fc9cf ON public.adc_treatment_room USING btree (department_id)`。
- `adc_treatment_room_pkey`：`CREATE UNIQUE INDEX adc_treatment_room_pkey ON public.adc_treatment_room USING btree (id)`。
- `room_department_code`：`CREATE UNIQUE INDEX room_department_code ON public.adc_treatment_room USING btree (department_id, code)`。

跨表及历史触发器：


## adc_treatment_step

模型：`clinical.TreatmentStep`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| plan_id | bigint | FK | 否 | `adc_treatment_plan.id` |
| step_key | uuid | UK | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_treatment_step_created_by_id_16f50de1_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_step_pkey`：`PRIMARY KEY (id)`。
- `adc_treatment_step_plan_id_c0599e3f_fk_adc_treatment_plan_id`：`FOREIGN KEY (plan_id) REFERENCES adc_treatment_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_treatment_step_step_key_key`：`UNIQUE (step_key)`。

索引（含条件唯一索引）：

- `adc_treatment_step_created_by_id_16f50de1`：`CREATE INDEX adc_treatment_step_created_by_id_16f50de1 ON public.adc_treatment_step USING btree (created_by_id)`。
- `adc_treatment_step_pkey`：`CREATE UNIQUE INDEX adc_treatment_step_pkey ON public.adc_treatment_step USING btree (id)`。
- `adc_treatment_step_plan_id_c0599e3f`：`CREATE INDEX adc_treatment_step_plan_id_c0599e3f ON public.adc_treatment_step USING btree (plan_id)`。
- `adc_treatment_step_step_key_key`：`CREATE UNIQUE INDEX adc_treatment_step_step_key_key ON public.adc_treatment_step USING btree (step_key)`。

跨表及历史触发器：

- `treatment_step_retained`：`CREATE TRIGGER treatment_step_retained BEFORE DELETE OR UPDATE ON public.adc_treatment_step FOR EACH ROW EXECUTE FUNCTION adc_clinical_history_guard()`。

## adc_treatment_type

模型：`registry.TreatmentType`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| code | character varying(24) | UK | 否 | — |
| name | character varying(120) | — | 否 | — |
| unit_definition | character varying(120) | — | 否 | — |
| standard_unit_price | numeric(12,2) | — | 否 | — |
| is_active | boolean | — | 否 | — |

数据库约束：

- `adc_treatment_type_code_key`：`UNIQUE (code)`。
- `adc_treatment_type_pkey`：`PRIMARY KEY (id)`。
- `treatment_price_nonnegative`：`CHECK ((standard_unit_price >= (0)::numeric))`。

索引（含条件唯一索引）：

- `adc_treatment_type_code_11978108_like`：`CREATE INDEX adc_treatment_type_code_11978108_like ON public.adc_treatment_type USING btree (code varchar_pattern_ops)`。
- `adc_treatment_type_code_key`：`CREATE UNIQUE INDEX adc_treatment_type_code_key ON public.adc_treatment_type USING btree (code)`。
- `adc_treatment_type_pkey`：`CREATE UNIQUE INDEX adc_treatment_type_pkey ON public.adc_treatment_type USING btree (id)`。

跨表及历史触发器：


## adc_user

模型：`accounts.UserAccount`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| password | character varying(128) | — | 否 | — |
| last_login | timestamp with time zone | — | 是 | — |
| is_superuser | boolean | — | 否 | — |
| username | character varying(150) | UK | 否 | — |
| first_name | character varying(150) | — | 否 | — |
| last_name | character varying(150) | — | 否 | — |
| email | character varying(254) | — | 否 | — |
| is_staff | boolean | — | 否 | — |
| is_active | boolean | — | 否 | — |
| date_joined | timestamp with time zone | — | 否 | — |
| dentist_id | bigint | UK / FK | 是 | `adc_dentist.id` |
| session_epoch | integer | — | 否 | — |

数据库约束：

- `account_session_epoch_positive`：`CHECK ((session_epoch >= 1))`。
- `adc_user_dentist_id_41944940_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_user_dentist_id_key`：`UNIQUE (dentist_id)`。
- `adc_user_pkey`：`PRIMARY KEY (id)`。
- `adc_user_session_epoch_check`：`CHECK ((session_epoch >= 0))`。
- `adc_user_username_key`：`UNIQUE (username)`。

索引（含条件唯一索引）：

- `adc_user_dentist_id_key`：`CREATE UNIQUE INDEX adc_user_dentist_id_key ON public.adc_user USING btree (dentist_id)`。
- `adc_user_pkey`：`CREATE UNIQUE INDEX adc_user_pkey ON public.adc_user USING btree (id)`。
- `adc_user_username_11f8da29_like`：`CREATE INDEX adc_user_username_11f8da29_like ON public.adc_user USING btree (username varchar_pattern_ops)`。
- `adc_user_username_key`：`CREATE UNIQUE INDEX adc_user_username_key ON public.adc_user USING btree (username)`。

跨表及历史触发器：


## adc_user_groups

模型：`accounts.UserAccount_groups`；ORM生成的连接表。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| useraccount_id | bigint | FK | 否 | `adc_user.id` |
| group_id | integer | FK | 否 | `auth_group.id` |

数据库约束：

- `adc_user_groups_group_id_0f3e1d7d_fk_auth_group_id`：`FOREIGN KEY (group_id) REFERENCES auth_group(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_user_groups_pkey`：`PRIMARY KEY (id)`。
- `adc_user_groups_useraccount_id_cdfc6c5e_fk_adc_user_id`：`FOREIGN KEY (useraccount_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_user_groups_useraccount_id_group_id_a85dd0fa_uniq`：`UNIQUE (useraccount_id, group_id)`。

索引（含条件唯一索引）：

- `adc_user_groups_group_id_0f3e1d7d`：`CREATE INDEX adc_user_groups_group_id_0f3e1d7d ON public.adc_user_groups USING btree (group_id)`。
- `adc_user_groups_pkey`：`CREATE UNIQUE INDEX adc_user_groups_pkey ON public.adc_user_groups USING btree (id)`。
- `adc_user_groups_useraccount_id_cdfc6c5e`：`CREATE INDEX adc_user_groups_useraccount_id_cdfc6c5e ON public.adc_user_groups USING btree (useraccount_id)`。
- `adc_user_groups_useraccount_id_group_id_a85dd0fa_uniq`：`CREATE UNIQUE INDEX adc_user_groups_useraccount_id_group_id_a85dd0fa_uniq ON public.adc_user_groups USING btree (useraccount_id, group_id)`。

跨表及历史触发器：


## adc_user_user_permissions

模型：`accounts.UserAccount_user_permissions`；ORM生成的连接表。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| useraccount_id | bigint | FK | 否 | `adc_user.id` |
| permission_id | integer | FK | 否 | `auth_permission.id` |

数据库约束：

- `adc_user_user_permis_permission_id_ce7f8ae8_fk_auth_perm`：`FOREIGN KEY (permission_id) REFERENCES auth_permission(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_user_user_permis_useraccount_id_8d0bb1bb_fk_adc_user_`：`FOREIGN KEY (useraccount_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_user_user_permission_useraccount_id_permissio_60b10b3a_uniq`：`UNIQUE (useraccount_id, permission_id)`。
- `adc_user_user_permissions_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `adc_user_user_permission_useraccount_id_permissio_60b10b3a_uniq`：`CREATE UNIQUE INDEX adc_user_user_permission_useraccount_id_permissio_60b10b3a_uniq ON public.adc_user_user_permissions USING btree (useraccount_id, permission_id)`。
- `adc_user_user_permissions_permission_id_ce7f8ae8`：`CREATE INDEX adc_user_user_permissions_permission_id_ce7f8ae8 ON public.adc_user_user_permissions USING btree (permission_id)`。
- `adc_user_user_permissions_pkey`：`CREATE UNIQUE INDEX adc_user_user_permissions_pkey ON public.adc_user_user_permissions USING btree (id)`。
- `adc_user_user_permissions_useraccount_id_8d0bb1bb`：`CREATE INDEX adc_user_user_permissions_useraccount_id_8d0bb1bb ON public.adc_user_user_permissions USING btree (useraccount_id)`。

跨表及历史触发器：


## adc_visit

模型：`scheduling.Visit`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_no | character varying(40) | UK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| dentist_id | bigint | FK | 否 | `adc_dentist.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| availability_slot_id | bigint | FK | 否 | `adc_availability_slot.id` |
| scheduled_start | timestamp with time zone | — | 否 | — |
| scheduled_end | timestamp with time zone | — | 否 | — |
| status | character varying(24) | — | 否 | — |
| attended | boolean | — | 否 | — |
| attended_at | timestamp with time zone | — | 是 | — |
| completed_at | timestamp with time zone | — | 是 | — |
| chief_complaint | text | — | 否 | — |
| special_needs | text | — | 否 | — |
| cancellation_party | character varying(8) | — | 否 | — |
| cancellation_reason | text | — | 否 | — |
| replaces_visit_id | bigint | UK / FK | 是 | `adc_visit.id` |
| lock_version | integer | — | 否 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_visit_availability_slot_id_14162f1f_fk_adc_avail`：`FOREIGN KEY (availability_slot_id) REFERENCES adc_availability_slot(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_clinic_id_7eabd51e_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_dentist_id_65507aa7_fk_adc_dentist_id`：`FOREIGN KEY (dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_lock_version_check`：`CHECK ((lock_version >= 0))`。
- `adc_visit_patient_id_55b243d8_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_pkey`：`PRIMARY KEY (id)`。
- `adc_visit_replaces_visit_id_218b6b6a_fk_adc_visit_id`：`FOREIGN KEY (replaces_visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_replaces_visit_id_key`：`UNIQUE (replaces_visit_id)`。
- `adc_visit_visit_no_key`：`UNIQUE (visit_no)`。
- `visit_attendance_consistent`：`CHECK (((attended AND (attended_at IS NOT NULL) AND ((status)::text = ANY ((ARRAY['CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[]))) OR ((NOT ((status)::text = ANY ((ARRAY['CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[]))) AND (NOT attended) AND (attended_at IS NULL))))`。
- `visit_cancellation_consistent`：`CHECK (((((cancellation_party)::text = ANY ((ARRAY['PATIENT'::character varying, 'CLINIC'::character varying])::text[])) AND ((status)::text = 'CANCELLED'::text) AND (NOT (cancellation_reason = ''::text))) OR ((NOT ((status)::text = 'CANCELLED'::text)) AND ((cancellation_party)::text = ''::text) AND (cancellation_reason = ''::text))))`。
- `visit_completion_consistent`：`CHECK (((((status)::text = ANY ((ARRAY['COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[])) AND (completed_at >= attended_at) AND (completed_at IS NOT NULL)) OR ((NOT ((status)::text = ANY ((ARRAY['COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[]))) AND (completed_at IS NULL))))`。
- `visit_dentist_no_overlap`：`EXCLUDE USING gist (tstzrange(scheduled_start, scheduled_end, '[)'::text) WITH &&, dentist_id WITH =) WHERE (((status)::text = ANY ((ARRAY['SCHEDULED'::character varying, 'CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[])))`。
- `visit_not_replace_self`：`CHECK ((NOT ((replaces_visit_id = id) AND (replaces_visit_id IS NOT NULL))))`。
- `visit_patient_no_overlap`：`EXCLUDE USING gist (tstzrange(scheduled_start, scheduled_end, '[)'::text) WITH &&, patient_id WITH =) WHERE (((status)::text = ANY ((ARRAY['SCHEDULED'::character varying, 'CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[])))`。
- `visit_status_valid`：`CHECK (((status)::text = ANY ((ARRAY['SCHEDULED'::character varying, 'CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying, 'CANCELLED'::character varying, 'NO_SHOW'::character varying, 'RESCHEDULED'::character varying])::text[])))`。
- `visit_time_order`：`CHECK ((scheduled_end > scheduled_start))`。

索引（含条件唯一索引）：

- `adc_visit_availability_slot_id_14162f1f`：`CREATE INDEX adc_visit_availability_slot_id_14162f1f ON public.adc_visit USING btree (availability_slot_id)`。
- `adc_visit_clinic_id_7eabd51e`：`CREATE INDEX adc_visit_clinic_id_7eabd51e ON public.adc_visit USING btree (clinic_id)`。
- `adc_visit_dentist_id_65507aa7`：`CREATE INDEX adc_visit_dentist_id_65507aa7 ON public.adc_visit USING btree (dentist_id)`。
- `adc_visit_patient_id_55b243d8`：`CREATE INDEX adc_visit_patient_id_55b243d8 ON public.adc_visit USING btree (patient_id)`。
- `adc_visit_pkey`：`CREATE UNIQUE INDEX adc_visit_pkey ON public.adc_visit USING btree (id)`。
- `adc_visit_replaces_visit_id_key`：`CREATE UNIQUE INDEX adc_visit_replaces_visit_id_key ON public.adc_visit USING btree (replaces_visit_id)`。
- `adc_visit_visit_no_bb4c80c0_like`：`CREATE INDEX adc_visit_visit_no_bb4c80c0_like ON public.adc_visit USING btree (visit_no varchar_pattern_ops)`。
- `adc_visit_visit_no_key`：`CREATE UNIQUE INDEX adc_visit_visit_no_key ON public.adc_visit USING btree (visit_no)`。
- `visit_clinic_time_idx`：`CREATE INDEX visit_clinic_time_idx ON public.adc_visit USING btree (clinic_id, scheduled_start)`。
- `visit_dentist_completed_idx`：`CREATE INDEX visit_dentist_completed_idx ON public.adc_visit USING btree (dentist_id, completed_at)`。
- `visit_dentist_no_overlap`：`CREATE INDEX visit_dentist_no_overlap ON public.adc_visit USING gist (tstzrange(scheduled_start, scheduled_end, '[)'::text), dentist_id) WHERE ((status)::text = ANY ((ARRAY['SCHEDULED'::character varying, 'CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[]))`。
- `visit_patient_no_overlap`：`CREATE INDEX visit_patient_no_overlap ON public.adc_visit USING gist (tstzrange(scheduled_start, scheduled_end, '[)'::text), patient_id) WHERE ((status)::text = ANY ((ARRAY['SCHEDULED'::character varying, 'CHECKED_IN'::character varying, 'COMPLETED'::character varying, 'CLOSED_NO_TREATMENT'::character varying])::text[]))`。

跨表及历史触发器：

- `adc_visit_final_consistency`：`CREATE CONSTRAINT TRIGGER adc_visit_final_consistency AFTER INSERT OR DELETE OR UPDATE ON public.adc_visit DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_visit_final()`。
- `visit_slot_guard`：`CREATE TRIGGER visit_slot_guard BEFORE INSERT OR UPDATE ON public.adc_visit FOR EACH ROW EXECUTE FUNCTION adc_check_visit_slot()`。

## adc_visit_record_version

模型：`care.VisitRecordVersion`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| revision_no | integer | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| outcome | character varying(16) | — | 否 | — |
| previous_version_id | bigint | FK | 是 | `adc_visit_record_version.id` |
| correction_request_id | bigint | UK / FK | 是 | `adc_correction_request.id` |
| prepared_by_id | bigint | FK | 否 | `adc_user.id` |
| reviewed_by_id | bigint | FK | 是 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| published_at | timestamp with time zone | — | 是 | — |
| allergy_review_snapshot | jsonb | — | 否 | — |
| billing_header_snapshot | jsonb | — | 否 | — |
| clinical_note | text | — | 否 | — |
| no_treatment_reason | text | — | 否 | — |
| total_amount | numeric(16,2) | — | 否 | — |
| currency | character varying(3) | — | 否 | — |

数据库约束：

- `adc_visit_record_ver_correction_request_i_ab2debb8_fk_adc_corre`：`FOREIGN KEY (correction_request_id) REFERENCES adc_correction_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_record_ver_previous_version_id_93f3b17a_fk_adc_visit`：`FOREIGN KEY (previous_version_id) REFERENCES adc_visit_record_version(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_record_version_correction_request_id_key`：`UNIQUE (correction_request_id)`。
- `adc_visit_record_version_final_consistency`：`TRIGGER DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_record_version_pkey`：`PRIMARY KEY (id)`。
- `adc_visit_record_version_prepared_by_id_5f3aa35b_fk_adc_user_id`：`FOREIGN KEY (prepared_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_record_version_reviewed_by_id_1d37d554_fk_adc_user_id`：`FOREIGN KEY (reviewed_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_record_version_revision_no_check`：`CHECK ((revision_no >= 0))`。
- `adc_visit_record_version_visit_id_04dceb5e_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `revision_positive`：`CHECK ((revision_no >= 1))`。
- `snapshots_are_objects`：`CHECK (((jsonb_typeof(allergy_review_snapshot) = 'object'::text) AND (jsonb_typeof(billing_header_snapshot) = 'object'::text)))`。
- `version_id_visit_unique`：`UNIQUE (id, visit_id)`。
- `version_money_valid`：`CHECK ((((currency)::text = 'CNY'::text) AND (total_amount >= (0)::numeric)))`。
- `version_not_previous_self`：`CHECK ((NOT ((previous_version_id = id) AND (previous_version_id IS NOT NULL))))`。
- `version_outcome_valid`：`CHECK (((outcome)::text = ANY ((ARRAY['TREATED'::character varying, 'NO_TREATMENT'::character varying, 'PHARMACY_ONLY'::character varying])::text[])))`。
- `version_publish_metadata`：`CHECK ((((published_at IS NOT NULL) AND ((state)::text = 'PUBLISHED'::text)) OR ((NOT ((state)::text = 'PUBLISHED'::text)) AND (published_at IS NULL))))`。
- `version_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['DRAFT'::character varying, 'PUBLISHED'::character varying, 'ABANDONED'::character varying])::text[])))`。
- `visit_revision_unique`：`UNIQUE (visit_id, revision_no)`。

索引（含条件唯一索引）：

- `adc_visit_record_version_correction_request_id_key`：`CREATE UNIQUE INDEX adc_visit_record_version_correction_request_id_key ON public.adc_visit_record_version USING btree (correction_request_id)`。
- `adc_visit_record_version_pkey`：`CREATE UNIQUE INDEX adc_visit_record_version_pkey ON public.adc_visit_record_version USING btree (id)`。
- `adc_visit_record_version_prepared_by_id_5f3aa35b`：`CREATE INDEX adc_visit_record_version_prepared_by_id_5f3aa35b ON public.adc_visit_record_version USING btree (prepared_by_id)`。
- `adc_visit_record_version_previous_version_id_93f3b17a`：`CREATE INDEX adc_visit_record_version_previous_version_id_93f3b17a ON public.adc_visit_record_version USING btree (previous_version_id)`。
- `adc_visit_record_version_reviewed_by_id_1d37d554`：`CREATE INDEX adc_visit_record_version_reviewed_by_id_1d37d554 ON public.adc_visit_record_version USING btree (reviewed_by_id)`。
- `adc_visit_record_version_visit_id_04dceb5e`：`CREATE INDEX adc_visit_record_version_visit_id_04dceb5e ON public.adc_visit_record_version USING btree (visit_id)`。
- `one_draft_per_visit`：`CREATE UNIQUE INDEX one_draft_per_visit ON public.adc_visit_record_version USING btree (visit_id) WHERE ((state)::text = 'DRAFT'::text)`。
- `version_id_visit_unique`：`CREATE UNIQUE INDEX version_id_visit_unique ON public.adc_visit_record_version USING btree (id, visit_id)`。
- `visit_revision_unique`：`CREATE UNIQUE INDEX visit_revision_unique ON public.adc_visit_record_version USING btree (visit_id, revision_no)`。

跨表及历史触发器：

- `adc_visit_record_version_final_consistency`：`CREATE CONSTRAINT TRIGGER adc_visit_record_version_final_consistency AFTER INSERT OR DELETE OR UPDATE ON public.adc_visit_record_version DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION adc_check_visit_final()`。
- `published_version_guard`：`CREATE TRIGGER published_version_guard BEFORE DELETE OR UPDATE ON public.adc_visit_record_version FOR EACH ROW EXECUTE FUNCTION adc_protect_published_version()`。

## adc_visit_request

模型：`scheduling.VisitRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| visit_id | bigint | FK | 否 | `adc_visit.id` |
| description | character varying(500) | — | 否 | — |
| treatment_type_id | bigint | FK | 是 | `adc_treatment_type.id` |

数据库约束：

- `adc_visit_request_pkey`：`PRIMARY KEY (id)`。
- `adc_visit_request_treatment_type_id_a9447146_fk_adc_treat`：`FOREIGN KEY (treatment_type_id) REFERENCES adc_treatment_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_visit_request_visit_id_a2459cbd_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。

索引（含条件唯一索引）：

- `adc_visit_request_pkey`：`CREATE UNIQUE INDEX adc_visit_request_pkey ON public.adc_visit_request USING btree (id)`。
- `adc_visit_request_treatment_type_id_a9447146`：`CREATE INDEX adc_visit_request_treatment_type_id_a9447146 ON public.adc_visit_request USING btree (treatment_type_id)`。
- `adc_visit_request_visit_id_a2459cbd`：`CREATE INDEX adc_visit_request_visit_id_a2459cbd ON public.adc_visit_request USING btree (visit_id)`。

跨表及历史触发器：


## adc_wait_offer

模型：`coordination.WaitOffer`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| request_id | bigint | FK | 否 | `adc_wait_request.id` |
| plan_id | bigint | FK | 否 | `adc_schedule_plan.id` |
| slot_id | bigint | FK | 否 | `adc_availability_slot.id` |
| starts_at | timestamp with time zone | — | 否 | — |
| ends_at | timestamp with time zone | — | 否 | — |
| expires_at | timestamp with time zone | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| visit_id | bigint | UK / FK | 是 | `adc_visit.id` |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_wait_offer_pkey`：`PRIMARY KEY (id)`。
- `adc_wait_offer_plan_id_c61e2016_fk_adc_schedule_plan_id`：`FOREIGN KEY (plan_id) REFERENCES adc_schedule_plan(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_offer_request_id_1d32b897_fk_adc_wait_request_id`：`FOREIGN KEY (request_id) REFERENCES adc_wait_request(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_offer_slot_id_6e416543_fk_adc_availability_slot_id`：`FOREIGN KEY (slot_id) REFERENCES adc_availability_slot(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_offer_visit_id_7bdf85de_fk_adc_visit_id`：`FOREIGN KEY (visit_id) REFERENCES adc_visit(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_offer_visit_id_key`：`UNIQUE (visit_id)`。
- `offer_expires_before_visit`：`CHECK ((expires_at <= starts_at))`。
- `offer_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'ACCEPTED'::character varying, 'DECLINED'::character varying, 'EXPIRED'::character varying, 'REVOKED'::character varying])::text[])))`。
- `offer_time_order`：`CHECK ((ends_at > starts_at))`。
- `offer_visit_state`：`CHECK (((((state)::text = 'ACCEPTED'::text) AND (visit_id IS NOT NULL)) OR ((NOT ((state)::text = 'ACCEPTED'::text)) AND (visit_id IS NULL))))`。

索引（含条件唯一索引）：

- `adc_wait_offer_pkey`：`CREATE UNIQUE INDEX adc_wait_offer_pkey ON public.adc_wait_offer USING btree (id)`。
- `adc_wait_offer_plan_id_c61e2016`：`CREATE INDEX adc_wait_offer_plan_id_c61e2016 ON public.adc_wait_offer USING btree (plan_id)`。
- `adc_wait_offer_request_id_1d32b897`：`CREATE INDEX adc_wait_offer_request_id_1d32b897 ON public.adc_wait_offer USING btree (request_id)`。
- `adc_wait_offer_slot_id_6e416543`：`CREATE INDEX adc_wait_offer_slot_id_6e416543 ON public.adc_wait_offer USING btree (slot_id)`。
- `adc_wait_offer_visit_id_key`：`CREATE UNIQUE INDEX adc_wait_offer_visit_id_key ON public.adc_wait_offer USING btree (visit_id)`。
- `offer_expiry_idx`：`CREATE INDEX offer_expiry_idx ON public.adc_wait_offer USING btree (state, expires_at)`。
- `offer_one_pending_request`：`CREATE UNIQUE INDEX offer_one_pending_request ON public.adc_wait_offer USING btree (request_id) WHERE ((state)::text = 'PENDING'::text)`。
- `offer_slot_state_exp_idx`：`CREATE INDEX offer_slot_state_exp_idx ON public.adc_wait_offer USING btree (slot_id, state, expires_at)`。

跨表及历史触发器：


## adc_wait_request

模型：`coordination.WaitRequest`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| patient_id | bigint | FK | 否 | `adc_patient.id` |
| clinic_id | bigint | FK | 否 | `adc_clinic.id` |
| service_id | bigint | FK | 是 | `adc_booking_service.id` |
| preferred_dentist_id | bigint | FK | 是 | `adc_dentist.id` |
| earliest | timestamp with time zone | — | 否 | — |
| latest | timestamp with time zone | — | 否 | — |
| state | character varying(12) | — | 否 | — |
| created_by_id | bigint | FK | 否 | `adc_user.id` |
| created_at | timestamp with time zone | — | 否 | — |
| revision | integer | — | 否 | — |

数据库约束：

- `adc_wait_request_clinic_id_6daac263_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_request_created_by_id_40f07fce_fk_adc_user_id`：`FOREIGN KEY (created_by_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_request_patient_id_a5cbe983_fk_adc_patient_id`：`FOREIGN KEY (patient_id) REFERENCES adc_patient(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_request_pkey`：`PRIMARY KEY (id)`。
- `adc_wait_request_preferred_dentist_id_bc68cadd_fk_adc_denti`：`FOREIGN KEY (preferred_dentist_id) REFERENCES adc_dentist(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_wait_request_revision_check`：`CHECK ((revision >= 0))`。
- `adc_wait_request_service_id_4da6945a_fk_adc_booking_service_id`：`FOREIGN KEY (service_id) REFERENCES adc_booking_service(id) DEFERRABLE INITIALLY DEFERRED`。
- `wait_state_valid`：`CHECK (((state)::text = ANY ((ARRAY['WAITING'::character varying, 'OFFERED'::character varying, 'BOOKED'::character varying, 'WITHDRAWN'::character varying])::text[])))`。
- `wait_time_order`：`CHECK ((latest > earliest))`。

索引（含条件唯一索引）：

- `adc_wait_request_clinic_id_6daac263`：`CREATE INDEX adc_wait_request_clinic_id_6daac263 ON public.adc_wait_request USING btree (clinic_id)`。
- `adc_wait_request_created_by_id_40f07fce`：`CREATE INDEX adc_wait_request_created_by_id_40f07fce ON public.adc_wait_request USING btree (created_by_id)`。
- `adc_wait_request_patient_id_a5cbe983`：`CREATE INDEX adc_wait_request_patient_id_a5cbe983 ON public.adc_wait_request USING btree (patient_id)`。
- `adc_wait_request_pkey`：`CREATE UNIQUE INDEX adc_wait_request_pkey ON public.adc_wait_request USING btree (id)`。
- `adc_wait_request_preferred_dentist_id_bc68cadd`：`CREATE INDEX adc_wait_request_preferred_dentist_id_bc68cadd ON public.adc_wait_request USING btree (preferred_dentist_id)`。
- `adc_wait_request_service_id_4da6945a`：`CREATE INDEX adc_wait_request_service_id_4da6945a ON public.adc_wait_request USING btree (service_id)`。
- `wait_one_open_patient`：`CREATE UNIQUE INDEX wait_one_open_patient ON public.adc_wait_request USING btree (patient_id) WHERE ((state)::text = ANY ((ARRAY['WAITING'::character varying, 'OFFERED'::character varying])::text[]))`。

跨表及历史触发器：


## adc_web_login_ticket

模型：`accounts.WebLoginTicket`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| storage_key | character varying(255) | — | 否 | — |
| storage_sha256 | character varying(64) | — | 否 | — |
| storage_size | bigint | — | 是 | — |
| id | uuid | PK | 否 | — |
| browser_digest | character varying(64) | — | 否 | — |
| origin | character varying(255) | — | 否 | — |
| state | character varying(8) | — | 否 | — |
| identity_id | bigint | FK | 是 | `adc_external_identity.id` |
| identity_revision | integer | — | 是 | — |
| user_id | bigint | FK | 是 | `adc_user.id` |
| workspace_id | uuid | FK | 是 | `adc_workspace_context.id` |
| workspace_revision | integer | — | 是 | — |
| auth_digest | character varying(64) | — | 否 | — |
| image | bytea | — | 否 | — |
| expires_at | timestamp with time zone | — | 否 | — |
| decided_at | timestamp with time zone | — | 是 | — |
| consumed_at | timestamp with time zone | — | 是 | — |
| created_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_web_login_ticket_identity_id_868f07ed_fk_adc_exter`：`FOREIGN KEY (identity_id) REFERENCES adc_external_identity(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_web_login_ticket_identity_revision_check`：`CHECK ((identity_revision >= 0))`。
- `adc_web_login_ticket_pkey`：`PRIMARY KEY (id)`。
- `adc_web_login_ticket_storage_size_check`：`CHECK ((storage_size >= 0))`。
- `adc_web_login_ticket_user_id_e19a483d_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_web_login_ticket_workspace_id_ee39afab_fk_adc_works`：`FOREIGN KEY (workspace_id) REFERENCES adc_workspace_context(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_web_login_ticket_workspace_revision_check`：`CHECK ((workspace_revision >= 0))`。
- `web_login_approval_proof`：`CHECK (((NOT ((state)::text = ANY ((ARRAY['APPROVED'::character varying, 'CONSUMED'::character varying])::text[]))) OR ((identity_id IS NOT NULL) AND (identity_revision IS NOT NULL) AND (user_id IS NOT NULL) AND (workspace_id IS NOT NULL) AND (workspace_revision IS NOT NULL))))`。
- `web_login_known_state`：`CHECK (((state)::text = ANY ((ARRAY['PENDING'::character varying, 'APPROVED'::character varying, 'CONSUMED'::character varying, 'REJECTED'::character varying, 'EXPIRED'::character varying])::text[])))`。

索引（含条件唯一索引）：

- `adc_web_login_ticket_identity_id_868f07ed`：`CREATE INDEX adc_web_login_ticket_identity_id_868f07ed ON public.adc_web_login_ticket USING btree (identity_id)`。
- `adc_web_login_ticket_pkey`：`CREATE UNIQUE INDEX adc_web_login_ticket_pkey ON public.adc_web_login_ticket USING btree (id)`。
- `adc_web_login_ticket_user_id_e19a483d`：`CREATE INDEX adc_web_login_ticket_user_id_e19a483d ON public.adc_web_login_ticket USING btree (user_id)`。
- `adc_web_login_ticket_workspace_id_ee39afab`：`CREATE INDEX adc_web_login_ticket_workspace_id_ee39afab ON public.adc_web_login_ticket USING btree (workspace_id)`。
- `web_login_expiry`：`CREATE INDEX web_login_expiry ON public.adc_web_login_ticket USING btree (expires_at)`。

跨表及历史触发器：

- `web_login_private_image`：`CREATE TRIGGER web_login_private_image BEFORE INSERT OR UPDATE ON public.adc_web_login_ticket FOR EACH ROW EXECUTE FUNCTION adc_web_login_private_image_guard()`。

## adc_workspace_context

模型：`workspaces.WorkspaceContext`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | uuid | PK | 否 | — |
| user_id | bigint | FK | 否 | `adc_user.id` |
| role | character varying(16) | — | 否 | — |
| login_channel | character varying(8) | — | 否 | — |
| clinic_id | bigint | FK | 是 | `adc_clinic.id` |
| patient_grant_id | bigint | FK | 是 | `adc_patient_appointment_grant.id` |
| medical_proxy_id | bigint | FK | 是 | `adc_medical_proxy.id` |
| medical_proxy_revision | integer | — | 否 | — |
| revision | integer | — | 否 | — |
| updated_at | timestamp with time zone | — | 否 | — |

数据库约束：

- `adc_workspace_contex_medical_proxy_id_18701586_fk_adc_medic`：`FOREIGN KEY (medical_proxy_id) REFERENCES adc_medical_proxy(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_workspace_contex_patient_grant_id_d1d100c8_fk_adc_patie`：`FOREIGN KEY (patient_grant_id) REFERENCES adc_patient_appointment_grant(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_workspace_context_clinic_id_0ce9581c_fk_adc_clinic_id`：`FOREIGN KEY (clinic_id) REFERENCES adc_clinic(id) DEFERRABLE INITIALLY DEFERRED`。
- `adc_workspace_context_medical_proxy_revision_check`：`CHECK ((medical_proxy_revision >= 0))`。
- `adc_workspace_context_pkey`：`PRIMARY KEY (id)`。
- `adc_workspace_context_revision_check`：`CHECK ((revision >= 0))`。
- `adc_workspace_context_user_id_88d56c99_fk_adc_user_id`：`FOREIGN KEY (user_id) REFERENCES adc_user(id) DEFERRABLE INITIALLY DEFERRED`。
- `workspace_clinic_role`：`CHECK (((clinic_id IS NULL) OR ((role)::text = ANY ((ARRAY['MANAGER'::character varying, 'FRONT_DESK'::character varying, 'PHARMACIST'::character varying, 'NURSE'::character varying])::text[]))))`。
- `workspace_login_channel`：`CHECK ((((login_channel)::text = ''::text) OR (((login_channel)::text = 'PATIENT'::text) AND ((role)::text = ANY ((ARRAY[''::character varying, 'PATIENT'::character varying])::text[]))) OR (((login_channel)::text = 'STAFF'::text) AND (NOT ((role)::text = 'PATIENT'::text)))))`。
- `workspace_medical_subject`：`CHECK (((medical_proxy_id IS NULL) OR ((role)::text = 'PATIENT'::text)))`。
- `workspace_patient_subject`：`CHECK (((patient_grant_id IS NULL) OR ((role)::text = 'PATIENT'::text)))`。

索引（含条件唯一索引）：

- `adc_workspace_context_clinic_id_0ce9581c`：`CREATE INDEX adc_workspace_context_clinic_id_0ce9581c ON public.adc_workspace_context USING btree (clinic_id)`。
- `adc_workspace_context_medical_proxy_id_18701586`：`CREATE INDEX adc_workspace_context_medical_proxy_id_18701586 ON public.adc_workspace_context USING btree (medical_proxy_id)`。
- `adc_workspace_context_patient_grant_id_d1d100c8`：`CREATE INDEX adc_workspace_context_patient_grant_id_d1d100c8 ON public.adc_workspace_context USING btree (patient_grant_id)`。
- `adc_workspace_context_pkey`：`CREATE UNIQUE INDEX adc_workspace_context_pkey ON public.adc_workspace_context USING btree (id)`。
- `adc_workspace_context_user_id_88d56c99`：`CREATE INDEX adc_workspace_context_user_id_88d56c99 ON public.adc_workspace_context USING btree (user_id)`。

跨表及历史触发器：


## auth_group

模型：`auth.Group`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | integer | PK | 否 | — |
| name | character varying(150) | UK | 否 | — |

数据库约束：

- `auth_group_name_key`：`UNIQUE (name)`。
- `auth_group_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `auth_group_name_a6ea08ec_like`：`CREATE INDEX auth_group_name_a6ea08ec_like ON public.auth_group USING btree (name varchar_pattern_ops)`。
- `auth_group_name_key`：`CREATE UNIQUE INDEX auth_group_name_key ON public.auth_group USING btree (name)`。
- `auth_group_pkey`：`CREATE UNIQUE INDEX auth_group_pkey ON public.auth_group USING btree (id)`。

跨表及历史触发器：


## auth_group_permissions

模型：`auth.Group_permissions`；ORM生成的连接表。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | bigint | PK | 否 | — |
| group_id | integer | FK | 否 | `auth_group.id` |
| permission_id | integer | FK | 否 | `auth_permission.id` |

兼容性记录：`id`的模型类型为`integer`，实际数据库类型为`bigint`。本目录按实际类型记录；未执行缩窄字段或改写历史。

数据库约束：

- `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm`：`FOREIGN KEY (permission_id) REFERENCES auth_permission(id) DEFERRABLE INITIALLY DEFERRED`。
- `auth_group_permissions_group_id_b120cbf9_fk_auth_group_id`：`FOREIGN KEY (group_id) REFERENCES auth_group(id) DEFERRABLE INITIALLY DEFERRED`。
- `auth_group_permissions_group_id_permission_id_0cd325b0_uniq`：`UNIQUE (group_id, permission_id)`。
- `auth_group_permissions_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `auth_group_permissions_group_id_b120cbf9`：`CREATE INDEX auth_group_permissions_group_id_b120cbf9 ON public.auth_group_permissions USING btree (group_id)`。
- `auth_group_permissions_group_id_permission_id_0cd325b0_uniq`：`CREATE UNIQUE INDEX auth_group_permissions_group_id_permission_id_0cd325b0_uniq ON public.auth_group_permissions USING btree (group_id, permission_id)`。
- `auth_group_permissions_permission_id_84c5c92e`：`CREATE INDEX auth_group_permissions_permission_id_84c5c92e ON public.auth_group_permissions USING btree (permission_id)`。
- `auth_group_permissions_pkey`：`CREATE UNIQUE INDEX auth_group_permissions_pkey ON public.auth_group_permissions USING btree (id)`。

跨表及历史触发器：


## auth_permission

模型：`auth.Permission`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | integer | PK | 否 | — |
| name | character varying(255) | — | 否 | — |
| content_type_id | integer | FK | 否 | `django_content_type.id` |
| codename | character varying(100) | — | 否 | — |

数据库约束：

- `auth_permission_content_type_id_2f476e4b_fk_django_co`：`FOREIGN KEY (content_type_id) REFERENCES django_content_type(id) DEFERRABLE INITIALLY DEFERRED`。
- `auth_permission_content_type_id_codename_01ab375a_uniq`：`UNIQUE (content_type_id, codename)`。
- `auth_permission_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `auth_permission_content_type_id_2f476e4b`：`CREATE INDEX auth_permission_content_type_id_2f476e4b ON public.auth_permission USING btree (content_type_id)`。
- `auth_permission_content_type_id_codename_01ab375a_uniq`：`CREATE UNIQUE INDEX auth_permission_content_type_id_codename_01ab375a_uniq ON public.auth_permission USING btree (content_type_id, codename)`。
- `auth_permission_pkey`：`CREATE UNIQUE INDEX auth_permission_pkey ON public.auth_permission USING btree (id)`。

跨表及历史触发器：


## django_content_type

模型：`contenttypes.ContentType`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| id | integer | PK | 否 | — |
| app_label | character varying(100) | — | 否 | — |
| model | character varying(100) | — | 否 | — |

数据库约束：

- `django_content_type_app_label_model_76bd3d3b_uniq`：`UNIQUE (app_label, model)`。
- `django_content_type_pkey`：`PRIMARY KEY (id)`。

索引（含条件唯一索引）：

- `django_content_type_app_label_model_76bd3d3b_uniq`：`CREATE UNIQUE INDEX django_content_type_app_label_model_76bd3d3b_uniq ON public.django_content_type USING btree (app_label, model)`。
- `django_content_type_pkey`：`CREATE UNIQUE INDEX django_content_type_pkey ON public.django_content_type USING btree (id)`。

跨表及历史触发器：


## django_session

模型：`sessions.Session`。

| 列 | PostgreSQL类型 | 键 | 可空 | 引用 |
|---|---|---|---|---|
| session_key | character varying(40) | PK | 否 | — |
| session_data | text | — | 否 | — |
| expire_date | timestamp with time zone | — | 否 | — |

数据库约束：

- `django_session_pkey`：`PRIMARY KEY (session_key)`。

索引（含条件唯一索引）：

- `django_session_expire_date_a5c62663`：`CREATE INDEX django_session_expire_date_a5c62663 ON public.django_session USING btree (expire_date)`。
- `django_session_pkey`：`CREATE UNIQUE INDEX django_session_pkey ON public.django_session USING btree (session_key)`。
- `django_session_session_key_c0390e0f_like`：`CREATE INDEX django_session_session_key_c0390e0f_like ON public.django_session USING btree (session_key varchar_pattern_ops)`。

跨表及历史触发器：
