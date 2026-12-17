# Kubernetes · Gateway API

Gateway API 通过使用可扩展的、角色导向的、协议感知的配置机制来提供网络服务。它是一个附加组件，包含可提供动态基础设施配置和高级流量路由的 API 类别。

## 资源模型

Gateway API 被组织成不同的 API 类别，这些 API 类别具有相互依赖的关系，以支持组织中角色导向的特点。一个 Gateway 对象只能与一个 GatewayClass 相关联；GatewayClass 描述负责管理此类 Gateway 的网关控制器。各个（可以是多个）路由类别（例如 HTTPRoute）可以关联到此 Gateway 对象。Gateway 可以对能够挂接到其 listeners 的路由进行过滤，从而与路由形成双向信任模型。

## GatewayClass

Gateway 可以由不同的控制器实现，通常具有不同的配置。Gateway 必须引用某 GatewayClass，而后者中包含实现该类的控制器的名称。

## Gateway

Gateway 用来描述流量处理基础设施的一个实例。Gateway 定义了一个网络端点，该端点可用于处理流量，即对 Service 等后端进行过滤、平衡、拆分等。例如，Gateway 可以代表某个云负载均衡器，或配置为接受 HTTP 流量的集群内代理服务器。

默认情况下，Gateway 只接受来自同一命名空间的 Route。如果需要跨命名空间的 Route，则必须通过配置 allowedRoutes 来显式允许。

HTTPRoute 类别指定从 Gateway 监听器到后端网络端点的 HTTP 请求的路由行为。对于服务后端，实现可以将后端网络端点表示为服务 IP 或服务的支持 EndpointSlices。HTTPRoute 表示将被应用到下层 Gateway 实现的配置。例如，定义新的 HTTPRoute 可能会导致在云负载均衡器或集群内代理服务器中配置额外的流量路由。

## GRPCRoute

GRPCRoute 类别给出将 gRPC 请求从 Gateway 监听器转发到后端网络端点的路由行为。对于 Service 后端，其中一种实现方式可以将后端网络端点表示为 Service IP，或支撑此 Service 的若干 EndpointSlice。GRPCRoute 表示的是一些要应用于底层 Gateway 实现的配置。例如，定义一个新的 GRPCRoute 的操作可能会意味着要在云负载均衡器或集群内代理服务器中配置额外的流量路由。

支持 GRPCRoute 的 Gateway 必须支持 HTTP/2，且无需从 HTTP/1 升级，以确保 gRPC 流量能够正常传输。

在这种情况下，GRPCRoute 将匹配发往 svc.example.com 的所有流量，并应用其路由规则将流量转发到正确的后端。由于仅指定了一个匹配条件，只有发往 svc.example.com 的 com.example.User.Login 方法请求会被转发。其他请求方法的 RPC 调用都不会被此路由匹配。

## 标准合规性

Gateway API 涵盖广泛的功能并得到广泛实现。这种组合需要明确的标准合规性定义和测试，以确保 API 在任何地方使用时都能提供一致的体验。

## 从 Ingress 迁移

Gateway API 是 Ingress API 的后继者。但是其中不包括 Ingress 类型。因此，需要将现有 Ingress 资源一次性转换为 Gateway API 资源。

Gateway API 资源不是由 Kubernetes 原生实现的，而是被定义为受广泛实现支持的自定义资源。用户需要安装 Gateway API CRD 或按照所选实现的安装说明进行操作。安装完成后，使用入门指南来帮助你快速开始使用 Gateway API。
