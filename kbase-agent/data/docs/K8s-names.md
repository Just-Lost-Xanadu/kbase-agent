# Kubernetes · 对象名称和 ID

比如，在同一个名字空间中只能有一个名为 myapp-1234 的 Pod，但是可以命名一个 Pod 和一个 Deployment 同为 myapp-1234。

对于用户提供的非唯一性的属性，Kubernetes 提供了标签（Label）和注解（Annotation）机制。

## 名称

虽然你可以通过不同的 API 版本（如 v1 或 v1beta1）访问资源，但版本只是同一底层对象的不同表示。因为版本不是唯一标识的一部分，所以不能通过使用不同的 API 版本在同一个命名空间中创建名称和资源类型相同的两个对象。

当对象所代表的是一个物理实体（例如代表一台物理主机的 Node）时，如果在 Node 对象未被删除并重建的条件下，重新创建了同名的物理主机，则 Kubernetes 会将新的主机看作是老的主机，这可能会带来某种不一致性。

当在资源创建请求中提供 generateName 而不是 name 时，服务器可能会生成一个名称。使用 generateName 时，所提供的值将作为名称前缀，服务器会在其后附加一个生成的后缀。即使名称是自动生成的，它仍可能与现有名称冲突，从而导致 HTTP 409 响应。从 Kubernetes v1.31 及更高版本开始，这种情况发生的概率大大降低，因为服务器会尝试最多 8 次生成唯一名称，然后才返回 HTTP 409 响应。

## RFC 1123 标签名

当启用 RelaxedServiceNameValidation 特性门控时，Service 对象名称可以以数字开头。

## RFC 1035 标签名

尽管 RFC 1123 在技术上允许标签以数字开头，当前的 Kubernetes 实现要求 RFC 1035 和 RFC 1123 标签都以字母字符开头。例外情况是当为 Service 对象启用了 RelaxedServiceNameValidation 特性门控时，这允许 Service 名称以数字开头。

## 路径分段名称

某些资源类型要求名称能被安全地用作路径中的片段。换句话说，其名称不能是 .、..，也不可以包含 / 或 % 这些字符。

## UID

Kubernetes UID 是全局唯一标识符（也叫 UUID）。UUID 是标准化的，见 ISO/IEC 9834-8 和 ITU-T X.667。
