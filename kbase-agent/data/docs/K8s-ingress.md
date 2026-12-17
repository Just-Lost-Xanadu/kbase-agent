# Kubernetes · Ingress

Kubernetes 项目推荐使用 Gateway 而不是 Ingress。Ingress API 已经被冻结。

## Ingress 是什么？

Ingress 提供从集群外部到集群内服务的 HTTP 和 HTTPS 路由。流量路由由 Ingress 资源所定义的规则来控制。

通过配置，Ingress 可为 Service 提供外部可访问的 URL、对其流量作负载均衡、终止 SSL/TLS，以及基于名称的虚拟托管等能力。Ingress 控制器负责完成 Ingress 的工作，具体实现上通常会使用某个负载均衡器，不过也可以配置边缘路由器或其他前端来帮助处理流量。

Ingress 不会随意公开端口或协议。将 HTTP 和 HTTPS 以外的服务开放到 Internet 时，通常使用 Service.Type=NodePort 或 Service.Type=LoadBalancer 类型的 Service。

## 环境准备

你必须拥有一个 Ingress 控制器 才能满足 Ingress 的要求。仅创建 Ingress 资源本身没有任何效果。

理想情况下，所有 Ingress 控制器都应遵从参考规范。但实际上，各个 Ingress 控制器操作略有不同。

## Ingress 资源

Ingress 需要指定 apiVersion、kind、 metadata 和 spec 字段。Ingress 对象的命名必须是合法的 DNS 子域名名称。关于如何使用配置文件的一般性信息，请参见部署应用、配置容器、管理资源。Ingress 控制器经常使用注解来配置行为。请查阅你选择的 Ingress 控制器的文档，以了解预期和/或支持的注解。

Ingress 规约提供了配置负载均衡器或者代理服务器所需要的所有信息。最重要的是，其中包含对所有入站请求进行匹配的规则列表。Ingress 资源仅支持用于转发 HTTP(S) 流量的规则。

如果 ingressClassName 被省略，那么你应该定义一个默认的 Ingress 类。

有些 Ingress 控制器甚至可以在没有定义默认 IngressClass 的情况下工作。即使你使用的 Ingress 控制器能够在没有任何 IngressClass 的情况下运行，Kubernetes 项目仍然建议你定义一个默认的 IngressClass。

## Ingress 规则

通常会在 Ingress 控制器中配置 defaultBackend（默认后端），以便为无法与规约中任何路径匹配的所有请求提供服务。

## 默认后端

没有设置规则的 Ingress 将所有流量发送到同一个默认后端，而在这种情况下.spec.defaultBackend 则是负责处理请求的那个默认后端。defaultBackend 通常是 Ingress 控制器的配置选项，而非在 Ingress 资源中设置。如果未设置 .spec.rules，则必须设置 .spec.defaultBackend。如果未设置 defaultBackend，那么如何处理与所有规则都不匹配的流量将交由 Ingress 控制器决定（请参考你的 Ingress 控制器的文档以了解它是如何处理这种情况的）。

如果 Ingress 对象中主机和路径都没有与 HTTP 请求匹配，则流量将被路由到默认后端。

## 资源后端

Resource 后端是一个 ObjectRef 对象，指向同一名字空间中的另一个 Kubernetes 资源，将其视为 Ingress 对象。Resource 后端与 Service 后端是互斥的，在二者均被设置时会无法通过合法性检查。Resource 后端的一种常见用法是将所有入站数据导向保存静态资产的对象存储后端。

## 路径类型

如果路径的最后一个元素是请求路径中最后一个元素的子字符串，则不会被视为匹配（例如：/foo/bar 匹配 /foo/bar/baz, 但不匹配 /foo/barbaz）。

## 多重匹配

在某些情况下，Ingress 中会有多条路径与同一个请求匹配。这时匹配路径最长者优先。如果仍然有两条同等的匹配路径，则精确路径类型优先于前缀路径类型。

## 主机名通配符

主机名可以是精确匹配（例如 “foo.bar.com”）或者使用通配符来匹配（例如 “*.foo.com”）。精确匹配要求 HTTP host 头部字段与 host 字段值完全匹配。通配符匹配则要求 HTTP host 头部字段与通配符规则中的后缀部分相同。

## Ingress 类

Ingress 可以由不同的控制器实现，通常使用不同的配置。每个 Ingress 应当指定一个类，也就是一个对 IngressClass 资源的引用。IngressClass 资源包含额外的配置，其中包括应当实现该类的控制器名称。

IngressClass 中的 .spec.parameters 字段可用于引用其他资源以提供与该 IngressClass 相关的配置。

参数（parameters）的具体类型取决于你在 IngressClass 的 .spec.controller 字段中指定的 Ingress 控制器。

## IngressClass 的作用域

取决于你所使用的 Ingress 控制器，你可能可以使用集群作用域的参数或某个名字空间作用域的参数。

如果你设置了 .spec.parameters 字段且未设置 .spec.parameters.scope 字段，或是将 .spec.parameters.scope 字段设为了 Cluster，那么该 IngressClass 所引用的即是一个集群作用域的资源。参数的 kind（和 apiGroup 一起）指向一个集群作用域的 API 类型（可能是一个定制资源（Custom Resource）），而其 name 字段则进一步确定该 API 类型的一个具体的、集群作用域的资源。

如果你设置了 .spec.parameters 字段且将 .spec.parameters.scope 字段设为了 Namespace，那么该 IngressClass 将会引用一个名字空间作用域的资源。.spec.parameters.namespace 必须和此资源所处的名字空间相同。

参数的 kind（和 apiGroup 一起）指向一个命名空间作用域的 API 类型（例如：ConfigMap），而其 name 则进一步确定指定 API 类型的、位于你指定的命名空间中的具体资源。

## 已废弃的注解

在 Kubernetes 1.18 版本引入 IngressClass 资源和 ingressClassName 字段之前，Ingress 类是通过 Ingress 中的一个 kubernetes.io/ingress.class 注解来指定的。这个注解从未被正式定义过，但是得到了 Ingress 控制器的广泛支持。

Ingress 中新的 ingressClassName 字段用来替代该注解，但并非完全等价。注解通常用于引用实现该 Ingress 的控制器的名称，而这个新的字段则是对一个包含额外 Ingress 配置的 IngressClass 资源的引用，其中包括了 Ingress 控制器的名称。

## 默认 Ingress 类

如果集群中有多个 IngressClass 被标记为默认，准入控制器将阻止创建新的未指定 ingressClassName 的 Ingress 对象。解决这个问题需要确保集群中最多只能有一个 IngressClass 被标记为默认。

## 由单个 Service 来支持的 Ingress

现有的 Kubernetes 概念允许你暴露单个 Service（参见替代方案）。你也可以使用 Ingress 并设置无规则的默认后端来完成这类操作。

其中 203.0.113.123 是由 Ingress 控制器分配的 IP，用以服务于此 Ingress。

Ingress 控制器和负载平衡器的 IP 地址分配操作可能需要一两分钟。在此之前，你通常会看到地址字段的取值为 。

## 简单扇出

此 Ingress 控制器构造一个特定于实现的负载均衡器来供 Ingress 使用，前提是 Service （service1、service2）存在。当它完成负载均衡器的创建时，你会在 Address 字段看到负载均衡器的地址。

取决于你所使用的 Ingress 控制器，你可能需要创建默认 HTTP 后端服务。

## 基于名称的虚拟主机服务

基于名称的虚拟主机支持将针对多个主机名的 HTTP 流量路由到同一 IP 地址上。

如果你所创建的 Ingress 资源没有在 rules 中定义主机，则规则可以匹配指向 Ingress 控制器 IP 地址的所有网络流量，而无需基于名称的虚拟主机。

## TLS

在 Ingress 中引用此 Secret 将会告诉 Ingress 控制器使用 TLS 加密从客户端到负载均衡器的通道。你要确保所创建的 TLS Secret 创建自包含 https-example.foo.com 的公共名称（Common Name，CN）的证书。这里的公共名称也被称为全限定域名（Fully Qualified Domain Name，FQDN）。

注意，不能针对默认规则使用 TLS，因为这样做需要为所有可能的子域名签发证书。因此，tls 字段中的 hosts 的取值需要与 rules 字段中的 host 完全匹配。

各种 Ingress 控制器在所支持的 TLS 特性上参差不齐。你应参考所选的 Ingress 控制器的文档，以了解 TLS 在你的环境中是如何工作的。

## 负载均衡

Ingress 控制器启动引导时使用一些适用于所有 Ingress 的负载均衡策略设置，例如负载均衡算法、后端权重方案等。更高级的负载均衡概念（例如持久会话、动态权重）尚未通过 Ingress 公开。你可以通过用于 Service 的负载均衡器来获取这些功能。

值得注意的是，尽管健康检查不是通过 Ingress 直接暴露的，在 Kubernetes 中存在就绪态探针这类等价的概念，供你实现相同的目的。请查阅特定控制器的说明文档。

## 跨可用区的失效

不同的云厂商使用不同的技术来实现跨故障域的流量分布。请查看相关 Ingress 控制器的文档以了解详细信息。
