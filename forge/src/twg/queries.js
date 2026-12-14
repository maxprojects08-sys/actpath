// Teamwork Graph queries ActPath runs, and the manifest scopes each one needs.
//
// Curated queries are typed GraphQL root fields on /gateway/api/graphql/twg; they need no registration.
// Persisted Cypher queries must be registered once per app (see forge/scripts/register-twg-queries.mjs) and are
// then run by key through `customQuery`. Raw `cypherQuery` is not available to new apps, so ActPath never sends
// Cypher text at runtime.
//
// Reference: https://developer.atlassian.com/platform/teamwork-graph/curated-queries/
//            https://developer.atlassian.com/platform/teamwork-graph/persisted-cypher-queries/

/** The page size cap of every Teamwork Graph field. */
export const PAGE_SIZE = 25;

/** Work items around the one being classified: its parent epic, children and linked items. */
export const WORK_ITEM_HIERARCHY = `query actpath_workItemHierarchy($id: ID!, $first: Int) {
  jiraWorkItemHierarchy(id: $id, kinds: [PARENT, CHILD, LINKED], first: $first) {
    edges { node { __typename ... on JiraWorkItem { id key summary description webUrl } } }
    pageInfo { hasNextPage endCursor }
  }
}`;

/** Recent comments, where teams often settle facts such as who takes the final decision. */
export const WORK_ITEM_COMMENTS = `query actpath_workItemComments($id: ID!, $since: String!, $first: Int) {
  jiraWorkItemComments(id: $id, since: $since, first: $first) {
    edges { node { __typename ... on JiraWorkItemComment { id content createdAt } } }
    pageInfo { hasNextPage endCursor }
  }
}`;

/** Goals the work item contributes to: they often say what the AI system is for. */
export const WORK_ITEM_GOALS = `query actpath_workItemGoals($id: ID!, $first: Int) {
  jiraWorkItemGoals(id: $id, first: $first) {
    edges { node { __typename ... on AtlassianGoal { id name description url } } }
    pageInfo { hasNextPage endCursor }
  }
}`;

/** Pull requests and repositories linked to the work item: evidence that the system is being built in-house. */
export const WORK_ITEM_DEV_ARTIFACTS = `query actpath_workItemDevArtifacts($id: ID!, $first: Int) {
  jiraWorkItemDevelopmentArtifacts(id: $id, first: $first) {
    edges { node {
      __typename
      ... on ExternalPullRequest { id title description url status }
      ... on ExternalRepository { id name }
    } }
    pageInfo { hasNextPage endCursor }
  }
}`;

/** Run a persisted Cypher query by key. Same connection shape for every persisted query. */
export const CUSTOM_QUERY = `query actpath_customQuery($queryKey: String!, $queryParams: CypherRequestParams, $first: Int) {
  customQuery(queryKey: $queryKey, queryParams: $queryParams, first: $first) {
    edges { node { columns { key value {
      __typename
      ... on CypherQueryResultNode { id data { __typename ... on ConfluencePage { id title webUrl } } }
      ... on CypherQueryResultListNode { nodes { id data { __typename ... on ConfluencePage { id title webUrl } } } }
    } } } }
    pageInfo { hasNextPage endCursor }
  }
}`;

/**
 * Persisted Cypher queries ActPath registers. There is no curated field from a Jira work item to the Confluence
 * pages it links, so this one has to be persisted. `content_entity_links_entity` is the generic "entity links
 * entity" relationship; the pattern is undirected because the docs list Confluence pages as its source.
 * The key the registration returns is read from the Forge variable named in `envVar`.
 */
export const PERSISTED_QUERIES = [
  {
    id: 'linkedConfluencePages',
    name: 'actpath-work-item-linked-confluence-pages',
    envVar: 'TWG_QUERY_KEY_LINKED_PAGES',
    // Undirected patterns are refused at registration ("Bidirectional relationships are not supported"), so both
    // directions are matched and joined with UNION. Registered on the demo site on 14 Dec 2026 (HTTP 201).
    cypher:
      'MATCH (item:JiraWorkItem {ari: $workItemAri})-[:content_entity_links_entity]->(page:ConfluencePage) RETURN page'
      + ' UNION MATCH (page:ConfluencePage)-[:content_entity_links_entity]->(item:JiraWorkItem {ari: $workItemAri}) RETURN page',
    paramsSchema: [{ name: 'workItemAri', type: 'ARI', required: true }],
  },
];

/**
 * Manifest scopes. Teamwork Graph returns empty results, not an error, when a scope on any hop is missing,
 * so every object type a query touches is listed, including the starting work item.
 */
export const READ_SCOPES = [
  'read:graph:issue:jira',
  'read:graph:issue-comment:jira',
  'read:graph:goal:atlassian',
  'read:graph:pull-request:external',
  'read:graph:repository:external',
  'read:graph:page:confluence',
];

/** Scopes for the `graph:connector` that writes ActPath findings into the graph. */
export const CONNECTOR_SCOPES = ['read:object:jira', 'write:object:jira', 'delete:object:jira'];
