import pytest

from supportops_async.queue.contracts import BrokerMessage
from supportops_async.queue.memory import InMemoryBroker
from supportops_async.store.sqlite import SQLiteTaskStore
from supportops_async.worker import Worker
from supportops_platform.contracts import Principal
from supportops_platform.service_runtime import ServiceWorker


def test_temporary_service_error_retries_through_real_p04_worker():
    runtime=ServiceWorker.__new__(ServiceWorker)
    calls=[]
    def execute(payload,step):
        calls.append(step)
        if len(calls)==1: raise TimeoutError('controlled temporary MCP failure')
        return {'recovered':True}
    runtime._run_job=execute
    store=SQLiteTaskStore();broker=InMemoryBroker()
    task,_=store.create({'steps':['triage']},'service-retry')
    broker.publish(BrokerMessage(task.task_id))
    worker=Worker(store,broker,runner=runtime.run_job)
    worker.run_once()
    assert store.get(task.task_id).status.value=='retrying'
    assert broker.dead_letters==[]
    worker.run_once()
    assert store.get(task.task_id).status.value=='done'
    assert store.get(task.task_id).attempts==2


def test_real_mcp_connection_refusal_is_retried_by_p04_worker(monkeypatch):
    import supportops_platform.service_runtime as service_runtime

    monkeypatch.setenv('MCP_SIGNING_SECRET','s'*48)
    monkeypatch.setenv('MCP_ISSUER','p05-test')
    monkeypatch.setenv('MCP_URL','http://127.0.0.1:9/mcp')
    actor=Principal('caller-a','tenant-a',frozenset({'support'}),frozenset({'crm:read'}))
    calls=[]
    runtime=ServiceWorker.__new__(ServiceWorker)
    def execute(payload,step):
        calls.append(step)
        if len(calls)==1:
            return service_runtime.call_tool(actor,'lookup_customer',{'customer_id':'c-1'})
        return {'recovered':True}
    runtime._run_job=execute
    store=SQLiteTaskStore();broker=InMemoryBroker()
    task,_=store.create({'steps':['triage']},'mcp-transport-retry')
    broker.publish(BrokerMessage(task.task_id))
    worker=Worker(store,broker,runner=runtime.run_job)
    worker.run_once()
    assert store.get(task.task_id).status.value=='retrying'
    assert broker.dead_letters==[]
    worker.run_once()
    assert store.get(task.task_id).status.value=='done'
    assert store.get(task.task_id).attempts==2


def test_permanent_service_error_is_sanitized_before_installed_p04_worker():
    from supportops_async.worker.runner import PermanentFailure

    runtime=ServiceWorker.__new__(ServiceWorker)
    runtime._run_job=lambda payload,step: (_ for _ in ()).throw(RuntimeError('PRIVATE TENANT TICKET BODY'))
    with pytest.raises(PermanentFailure) as raised:
        runtime.run_job({},'triage')
    assert str(raised.value)=='worker_failure'
    assert 'PRIVATE TENANT TICKET BODY' not in str(raised.value)

    store=SQLiteTaskStore();broker=InMemoryBroker()
    task,_=store.create({'steps':['triage']},'sanitized-worker-failure')
    broker.publish(BrokerMessage(task.task_id))
    assert Worker(store,broker,runner=runtime.run_job,max_attempts=1).run_once()
    failed=store.get(task.task_id)
    assert failed.status.value=='failed'
    assert failed.error=='worker_failure'
    assert 'PRIVATE TENANT TICKET BODY' not in repr(failed)


def test_worker_span_does_not_export_exception_payload(monkeypatch):
    from types import SimpleNamespace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    import supportops_platform.service_runtime as service_runtime
    from supportops_async.worker.runner import PermanentFailure

    exporter=InMemorySpanExporter()
    provider=TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(service_runtime.trace, 'get_tracer', lambda name: provider.get_tracer(name))

    runtime=ServiceWorker.__new__(ServiceWorker)
    runtime.queue=SimpleNamespace(
        job=lambda _: {'id':'job-1','generation':0,'status':'queued','trace_context':{}},
        authorization_active=lambda *_: True,
        effect_exists=lambda *_: False,
    )
    sentinel = 'OFFLINE_WORKER_EXCEPTION_SENTINEL'
    runtime.store=SimpleNamespace(get_ticket=lambda *_: (_ for _ in ()).throw(RuntimeError(sentinel)))
    runtime.queue.actor=lambda _: object()

    with pytest.raises(PermanentFailure, match='worker_failure'):
        runtime.run_job({'job_id':'job-1','generation':0},'triage')
    spans=exporter.get_finished_spans()
    assert len(spans)==1
    assert spans[0].events==()
    assert spans[0].status.description is None
    assert sentinel not in repr(spans[0])
    assert all(sentinel not in str(value) for value in spans[0].attributes.values())
    provider.shutdown()


def test_agent_triage_span_does_not_export_exception_status(monkeypatch):
    from types import SimpleNamespace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    import supportops_platform.service_runtime as service_runtime
    from supportops_async.worker.runner import PermanentFailure

    exporter=InMemorySpanExporter()
    provider=TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(service_runtime.trace, 'get_tracer', lambda name: provider.get_tracer(name))
    sentinel='OFFLINE_TRIAGE_EXCEPTION_SENTINEL'
    ticket=SimpleNamespace(subject='safe',body='safe',customer_id='customer-a',id='ticket-1')
    runtime=ServiceWorker.__new__(ServiceWorker)
    runtime.queue=SimpleNamespace(
        job=lambda _: {'id':'job-2','generation':0,'status':'queued','trace_context':{},'ticket_id':'ticket-1','approval_id':None,'idempotency_key':'triage-2'},
        authorization_active=lambda *_: True,
        effect_exists=lambda *_: False,
        actor=lambda _: object(),
    )
    runtime.store=SimpleNamespace(get_ticket=lambda *_: ticket)
    runtime.retriever=object()
    monkeypatch.setattr(service_runtime,'guard',lambda *_args,**_kwargs: SimpleNamespace(action='allow'))
    monkeypatch.setattr(service_runtime,'run_configured_triage',lambda *_args,**_kwargs: (_ for _ in ()).throw(ValueError(sentinel)))

    with pytest.raises(PermanentFailure, match='invalid_input'):
        runtime.run_job({'job_id':'job-2','generation':0},'triage')
    spans=exporter.get_finished_spans()
    assert {span.name for span in spans}=={'worker.run','agent.triage'}
    for span in spans:
        assert span.events==()
        assert span.status.description is None
        assert sentinel not in repr(span)
        assert all(sentinel not in str(value) for value in span.attributes.values())
    provider.shutdown()


def test_locked_sdk_default_automatic_status_contains_exception_message():
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    exporter=InMemorySpanExporter()
    provider=TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    sentinel='OFFLINE_DEFAULT_STATUS_CONTROL'
    with pytest.raises(ValueError):
        with provider.get_tracer('default-status-control').start_as_current_span(
            'default-status', record_exception=False
        ):
            raise ValueError(sentinel)
    span=exporter.get_finished_spans()[0]
    assert span.events==()
    assert sentinel in str(span.status.description)
    provider.shutdown()


def test_all_p05_owned_spans_disable_exception_events_and_status():
    import ast
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    violations=[]
    for source in [* (root / 'supportops_platform').rglob('*.py'), * (root / 'scripts').rglob('*.py')]:
        tree=ast.parse(source.read_text(encoding='utf-8'),filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute):
                continue
            if node.func.attr != 'start_as_current_span':
                continue
            safe_options={
                keyword.arg
                for keyword in node.keywords
                if isinstance(keyword.value,ast.Constant) and keyword.value.value is False
            }
            if not {'record_exception','set_status_on_exception'}.issubset(safe_options):
                violations.append(f'{source.relative_to(root)}:{node.lineno}')
    assert violations == []


def test_auth_failure_inside_exception_group_is_not_transient():
    from supportops_platform.service_runtime import _is_transient_transport_error

    assert not _is_transient_transport_error(ExceptionGroup('mcp', [ConnectionError('offline'), PermissionError('denied')]))
    assert not _is_transient_transport_error(ExceptionGroup('mcp', [PermissionError('denied')]))


def test_botocore_endpoint_and_read_timeouts_are_transient():
    from botocore.exceptions import EndpointConnectionError, ReadTimeoutError
    from supportops_platform.service_runtime import _is_transient_transport_error

    assert _is_transient_transport_error(EndpointConnectionError(endpoint_url='http://localhost'))
    assert _is_transient_transport_error(ReadTimeoutError(endpoint_url='http://localhost', error=TimeoutError()))
    assert _is_transient_transport_error(ExceptionGroup('nested', [ExceptionGroup('mcp', [ConnectionError('offline')])]))


def test_botocore_connect_and_closed_errors_are_transient():
    from botocore.exceptions import ConnectionClosedError, ConnectTimeoutError
    from supportops_platform.service_runtime import _is_transient_transport_error

    assert _is_transient_transport_error(ConnectTimeoutError(endpoint_url='http://localhost'))
    assert _is_transient_transport_error(ConnectionClosedError(endpoint_url='http://localhost'))


def test_botocore_permanent_client_error_is_not_transient():
    from botocore.exceptions import ClientError
    from supportops_platform.service_runtime import _is_transient_transport_error

    error=ClientError({'Error':{'Code':'AccessDenied','Message':'denied'}},'ReceiveMessage')
    assert not _is_transient_transport_error(error)


def test_standalone_worker_loop_retries_transport_and_surfaces_permanent_errors():
    from botocore.exceptions import EndpointConnectionError
    from supportops_platform.service_runtime import _run_once_with_retry

    class FailingWorker:
        def __init__(self, error): self.error=error
        def run_once(self): raise self.error

    delays=[]
    assert _run_once_with_retry(FailingWorker(EndpointConnectionError(endpoint_url='http://localhost')),sleep=delays.append) is False
    assert delays==[1]
    with pytest.raises(PermissionError):
        _run_once_with_retry(FailingWorker(PermissionError('denied')),sleep=delays.append)


def test_failure_trace_probe_polls_only_jaeger_until_correlated_worker_spans_arrive():
    from types import SimpleNamespace

    from scripts.check_failure_privacy import read_failure_trace

    replies = iter([
        {"data": []},
        {"data": [{"spans": [{"operationName": "worker.run"}]}]},
        {"data": [{"spans": [{"operationName": "worker.run"}, {"operationName": "agent.triage"}]}]},
    ])
    requests = []
    sleeps = []

    def get(url, *, timeout):
        requests.append((url, timeout))
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: next(replies))

    payload, spans, observed = read_failure_trace(
        "a" * 32, get=get, sleep=sleeps.append, attempts=4
    )

    assert observed
    assert {span["operationName"] for span in spans} == {"worker.run", "agent.triage"}
    assert payload["data"]
    assert len(requests) == 3
    assert all(url == "http://jaeger:16686/api/traces/" + "a" * 32 for url, _ in requests)
    assert all(timeout == 2 for _, timeout in requests)
    assert sleeps == [0.25, 0.25]


def test_failure_trace_probe_fails_closed_after_bounded_read_only_polls():
    from types import SimpleNamespace

    from scripts.check_failure_privacy import read_failure_trace

    requests = []
    payload, spans, observed = read_failure_trace(
        "b" * 32,
        get=lambda url, **_: requests.append(url) or SimpleNamespace(
            raise_for_status=lambda: None, json=lambda: {"data": []}
        ),
        sleep=lambda _seconds: None,
        attempts=2,
    )

    assert not observed
    assert payload == {"data": []}
    assert spans == []
    assert len(requests) == 2


def test_failure_trace_probe_rejects_unbounded_or_untrusted_identifiers():
    from scripts.check_failure_privacy import read_failure_trace

    requests = []
    for trace_id, attempts in [("../private", 2), ("a" * 32, 0), ("b" * 32, True), ("c" * 32, 121)]:
        with pytest.raises(ValueError):
            read_failure_trace(
                trace_id,
                get=lambda *args, **kwargs: requests.append((args, kwargs)),
                attempts=attempts,
            )
    assert requests == []


def _triage_runtime(monkeypatch, raised, finished):
    import supportops_platform.service_runtime as service_runtime
    from types import SimpleNamespace

    ticket=SimpleNamespace(subject='Goodwill',body='Customer asked for a goodwill credit.',customer_id='customer-a',id='ticket-1')
    runtime=ServiceWorker.__new__(ServiceWorker)
    runtime.queue=SimpleNamespace(
        job=lambda _: {'id':'job-3','generation':0,'status':'queued','trace_context':{},'ticket_id':'ticket-1','approval_id':None,'idempotency_key':'triage-3'},
        authorization_active=lambda *_: True,
        effect_exists=lambda *_: False,
        actor=lambda _: object(),
        finish=lambda job_id,status,result,generation: finished.append((job_id,status,result)),
    )
    runtime.store=SimpleNamespace(get_ticket=lambda *_: ticket)
    runtime.retriever=object()
    monkeypatch.setattr(service_runtime,'guard',lambda *_args,**_kwargs: SimpleNamespace(action='allow'))
    monkeypatch.setattr(service_runtime,'run_configured_triage',lambda *_args,**_kwargs: (_ for _ in ()).throw(raised))
    return runtime


def test_a_ticket_the_sources_do_not_answer_is_handed_to_a_person_not_failed(monkeypatch):
    from supportops_platform.agents.accounted import NoEvidence

    finished=[]
    runtime=_triage_runtime(monkeypatch, NoEvidence('no_evidence'), finished)
    result=runtime.run_job({'job_id':'job-3','generation':0},'triage')
    assert result['escalated'] is True and result['stop_reason']=='no_evidence' and result['citations']==[]
    assert finished==[('job-3','succeeded',result)]
    assert 'goodwill' not in repr(result).lower()


@pytest.mark.parametrize('reason,code',[
    ('worker_contract','model_contract'),('citation_contract','model_contract'),('budget_exhausted','budget_unavailable'),
    ('all_keys_rate_limited','provider_unavailable'),('provider_status_401','provider_unavailable'),
    ('retrieval_refused','retrieval_refused'),('execution_limit','execution_limit'),('something_new','invalid_input'),
])
def test_a_model_denial_reports_its_fixed_code_not_a_generic_input_error(monkeypatch, reason, code):
    from supportops_async.worker.runner import PermanentFailure
    from supportops_platform.agents.accounted import AccountedDenied
    from supportops_platform.async_tasks.failures import failure_code

    runtime=_triage_runtime(monkeypatch, AccountedDenied(reason), [])
    with pytest.raises(PermanentFailure) as raised:
        runtime.run_job({'job_id':'job-3','generation':0},'triage')
    assert str(raised.value)==code
    # The API reader passes the code through unchanged: it is on the allowlist.
    assert failure_code(code)==code


def test_an_escalated_run_finishes_as_handed_to_a_person(monkeypatch):
    import supportops_platform.service_runtime as service_runtime
    from types import SimpleNamespace

    finished=[]
    runtime=_triage_runtime(monkeypatch, None, finished)
    decision=SimpleNamespace(response='')
    execution=SimpleNamespace(result=SimpleNamespace(decision=decision,stop_reason='escalated',trace=[1,2,3]),
                              citations=(),live_metrics=None,llm_steps=None)
    monkeypatch.setattr(service_runtime,'run_configured_triage',lambda *_args,**_kwargs: execution)
    monkeypatch.setattr(service_runtime,'call_tool',lambda *_args,**_kwargs: {'invoice_id':'inv-a-1'})
    runtime._customer_record=lambda *_: {'id':'customer-a'}
    runtime.queue.actor=lambda _: SimpleNamespace(tenant_id='tenant-a')
    result=runtime.run_job({'job_id':'job-3','generation':0},'triage')
    assert result['escalated'] is True and result['stop_reason']=='escalated'
    assert result['response']=='The agents handed this ticket to a support agent.'
    assert finished==[('job-3','succeeded',result)]
