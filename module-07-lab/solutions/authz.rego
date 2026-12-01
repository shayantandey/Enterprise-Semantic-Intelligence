# The one policy source of the lab. Open Policy Agent (OPA) evaluates it; every enforcement point asks OPA and none of
# them holds a copy of the rules. The facts it reasons over (users, roles, what each role may use) are in data.json.
#
# An enforcement point sends an input such as
#   {"user": "farid", "source": "graph", "resource": "contracts"}
# and reads back the object `decision`. For a composed answer it sends
#   {"user": "farid", "required": [{"source": "metrics", "resource": "procurement"}, {"source": "graph", "resource": "quality"}]}
# and reads back `conclusion`.
package corvane.authz

default allow := false
default conclusion := false

# permits(user, source, resource) is true when the user's role lists the resource for that source in data.json.
#   data.corvane.users[user].role          the role of a user, for example "finance_analyst"
#   data.corvane.roles[role][source]       the resources of that role for a source, for example ["network"]
# A user, role or source that data.json does not know makes the rule undefined, which OPA treats as not true: deny by default.
permits(user, source, resource) if {
	# Answer. Hint given: two lines. Look up the user's role, then test that the resource is in the role's list for the source:  resource in data.corvane.roles[role][source]
	role := data.corvane.users[user].role
	resource in data.corvane.roles[role][source]
}

# A metric that has been withdrawn during an incident is denied for everyone, whatever their role (lab 5 uses this).
withdrawn if {
	input.source == "metrics"
	data.corvane.withdrawn_metrics[input.metric]
}

allow if {
	permits(input.user, input.source, input.resource)
	not withdrawn
}

# deny-if-any-source-denies: a conclusion drawn from several sources is allowed only when the user may use every one of them.
conclusion if {
	# Answer. Hint given: two lines. There must be at least one required resource (count(input.required) > 0), and every one must be permitted:  every need in input.required { permits(input.user, need.source, need.resource) }
	count(input.required) > 0
	every need in input.required { permits(input.user, need.source, need.resource) }
}

# What a user may use at one source, for the enforcement points that filter: named graphs, document audiences.
entitled contains resource if {
	role := data.corvane.users[input.user].role
	some resource in data.corvane.roles[role][input.source]
}

role_of_user := data.corvane.users[input.user].role

default role_name := "unknown"

role_name := role_of_user

reason := sprintf("The metric %s is withdrawn: %s", [input.metric, data.corvane.withdrawn_metrics[input.metric]]) if {
	withdrawn
} else := "The user is not known to the policy, so the request is denied." if {
	not data.corvane.users[input.user]
} else := sprintf("The role may use %s: %s.", [input.source, input.resource]) if {
	allow
} else := sprintf("The role is not entitled to %s: %s.", [input.source, input.resource])

decision := {"allow": allow, "role": role_name, "reason": reason, "policy_version": data.corvane.version}
