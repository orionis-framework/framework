# Mail

Orionis composes email from a message envelope, content, and attachments. It renders configured views, reads attachments from storage, and passes the resulting MIME message to a transport. The usual application entry points are `Mail` and an injected `IMailManager`.

| Goal | Guide |
| --- | --- |
| Declare recipients, compose bodies, and add storage attachments | [Composing mail](composing-mail.md) |
| Send from a booted app, use callbacks, and interpret delivery results | [Sending and results](sending-and-results.md) |
| Choose a mailer, configure SMTP, publish an `.eml`, or add a driver | [Transports and extensions](transports-and-extensions.md) |
| Look up public imports, signatures, and exception types | [API reference](api-reference.md) |

## Requirements

Orionis requires Python 3.14 or later. Application sends need a booted app, a sender declared in the message or mail config, and a configured mailer. View-backed bodies and storage attachments use the application's view and storage services. Use the `file` mailer for an isolated local delivery check.

Read the [View manual](../../../view/docs/en/README.md) for templates and the [Storage manual](../../../storage/docs/en/README.md) for disks and attachment paths.

[Module index and compatibility examples](../README.md) · [Español](../es/README.md) · [llms.txt](../llms.txt)
