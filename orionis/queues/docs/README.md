# Queues and jobs

`orionis.queues` submits serializable Python jobs and runs their async handlers
through the application container. Use the default `sync` connection to execute
in the submitting task, or `database`/`redis` to hand work to a worker.

A **connection** selects a backend; a **queue** names a channel on it.
Awaiting `Queue.dispatch(job)` serializes the declared state and submits a
versioned envelope. Durable workers reserve it for a limited time, restore
the job in a new dependency scope and acknowledge, retry or record a failure.
A successful dispatch returns a job ID, not the handler result. A reservation
does not guarantee exactly-once business effects.

| Task | Guide |
| --- | --- |
| Define a job, inject services, choose routing and delay | [Jobs and dispatch](en/jobs-and-dispatch.md) |
| Keep one active job per class or record | [Prevent duplicate jobs](en/jobs-and-dispatch.md#prevent-duplicate-jobs) |
| Choose storage, set timeouts or prepare tables | [Drivers and configuration](en/drivers-and-configuration.md) |
| Run workers, diagnose retries or recover a failure | [Workers and failures](en/workers-and-failures.md) |
| Look up public imports, signatures and return values | [API reference](en/api-reference.md) |

[English manual](en/README.md) · [Manual en español](README.es.md) · [Agent index](llms.txt)
