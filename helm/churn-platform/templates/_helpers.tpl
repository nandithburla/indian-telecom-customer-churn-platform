{{/* Common labels added to every resource, so they are easy to find and select. */}}
{{- define "churn.labels" -}}
app.kubernetes.io/part-of: churn-platform
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end }}

{{/* Pod security settings shared by both containers: no privilege escalation, no Linux capabilities. */}}
{{- define "churn.containerSecurity" -}}
allowPrivilegeEscalation: false
capabilities:
  drop: ["ALL"]
seccompProfile:
  type: RuntimeDefault
{{- end }}
