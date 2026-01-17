"""Neo4j client for knowledge graph operations."""

import logging
from typing import Any, Dict, List, Optional

from neo4j import AsyncGraphDatabase, AsyncDriver

from .exceptions import GraphQueryError
from .models import EntityType, RelationshipType

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Async Neo4j client for knowledge graph operations."""
    
    def __init__(
        self,
        uri: str,
        user: str,
        password: str,
        database: str = "neo4j",
    ) -> None:
        """Initialize Neo4j client.
        
        Args:
            uri: Neo4j connection URI (e.g., bolt://localhost:7687)
            user: Database user
            password: Database password
            database: Database name (default: neo4j)
        """
        self.uri = uri
        self.user = user
        self.password = password
        self.database = database
        self._driver: Optional[AsyncDriver] = None
    
    async def connect(self) -> None:
        """Connect to Neo4j database."""
        try:
            self._driver = AsyncGraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password),
            )
            await self._driver.verify_connectivity()
            logger.info("Successfully connected to Neo4j at %s", self.uri)
        except Exception as e:
            logger.error("Failed to connect to Neo4j: %s", e)
            raise GraphQueryError("", f"Cannot connect to Neo4j: {e}")
    
    async def close(self) -> None:
        """Close Neo4j connection."""
        if self._driver:
            await self._driver.close()
            logger.info("Closed Neo4j connection")
    
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a Cypher query.
        
        Args:
            query: Cypher query string
            parameters: Query parameters
            
        Returns:
            List of result records as dictionaries
            
        Raises:
            GraphQueryError: If query execution fails
        """
        if not self._driver:
            raise GraphQueryError(query, "Not connected to Neo4j")
        
        parameters = parameters or {}
        
        try:
            async with self._driver.session(database=self.database) as session:
                result = await session.run(query, parameters)
                
                # Convert to list of dictionaries
                data = []
                async for record in result:
                    data.append(dict(record))
                
                return data
        except Exception as e:
            logger.error("Query execution failed: %s", e)
            raise GraphQueryError(query, f"Query execution failed: {e}")
    
    async def create_constraints(self) -> None:
        """Create database constraints for entity uniqueness."""
        constraints = [
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
            "CREATE CONSTRAINT entity_qualified_name IF NOT EXISTS FOR (e:Entity) REQUIRE e.qualified_name IS UNIQUE",
            "CREATE CONSTRAINT file_path IF NOT EXISTS FOR (f:File) REQUIRE f.path IS UNIQUE",
        ]
        
        for constraint_query in constraints:
            try:
                await self.execute_query(constraint_query)
                logger.info("Created constraint: %s", constraint_query)
            except Exception as e:
                logger.warning("Could not create constraint (may already exist): %s", e)
    
    async def create_entity(self, entity: Dict[str, Any]) -> None:
        """Create a single entity node.
        
        Args:
            entity: Entity data dictionary
        """
        # Sanitize entity to ensure only primitive types
        sanitized_entity = self._sanitize_entity(entity)
        
        # Use MERGE on qualified_name to handle duplicates (unique constraint)
        query = """
        MERGE (e:Entity {qualified_name: $entity.qualified_name})
        SET e = $entity
        RETURN e
        """
        
        await self.execute_query(query, {"entity": sanitized_entity})
        logger.debug("Created/updated entity: %s", entity.get("id"))
    
    def _sanitize_entity(self, entity: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize entity properties for Neo4j storage.
        
        Neo4j only accepts primitive types (str, int, float, bool) or arrays thereof.
        Nested dictionaries and objects are converted to JSON strings.
        
        Args:
            entity: Entity dictionary
            
        Returns:
            Sanitized entity dictionary
        """
        import json
        sanitized = {}
        for key, value in entity.items():
            if value is None:
                sanitized[key] = None
            elif isinstance(value, (str, int, float, bool)):
                sanitized[key] = value
            elif isinstance(value, list):
                # Check if list contains only primitives
                if all(isinstance(item, (str, int, float, bool)) for item in value):
                    sanitized[key] = value
                else:
                    # Convert complex list to JSON string
                    sanitized[key] = json.dumps(value)
            elif isinstance(value, dict):
                # Convert nested dict to JSON string
                sanitized[key] = json.dumps(value)
            else:
                # Convert other types to string
                sanitized[key] = str(value)
        return sanitized
    
    async def create_entities_batch(self, entities: List[Dict[str, Any]]) -> None:
        """Create multiple entities in a single transaction.
        
        Args:
            entities: List of entity data dictionaries
        """
        if not entities:
            return
        
        # Sanitize all entities to ensure only primitive types
        sanitized_entities = [self._sanitize_entity(e) for e in entities]
        
        # Use MERGE on qualified_name to handle duplicates (unique constraint)
        # Only set id on CREATE to avoid constraint violations with existing nodes
        # Try with APOC first, fallback to simpler approach
        query_with_apoc = """
        UNWIND $entities AS entity
        MERGE (e:Entity {qualified_name: entity.qualified_name})
        ON CREATE SET e = entity
        ON MATCH SET e += apoc.map.removeKeys(entity, ['id'])
        """
        
        query_without_apoc = """
        UNWIND $entities AS entity
        MERGE (e:Entity {qualified_name: entity.qualified_name})
        ON CREATE SET e = entity
        ON MATCH SET e.name = entity.name,
                     e.type = entity.type,
                     e.file_path = entity.file_path,
                     e.line_start = entity.line_start,
                     e.line_end = entity.line_end,
                     e.docstring = entity.docstring,
                     e.metadata = entity.metadata
        """
        
        try:
            await self.execute_query(query_with_apoc, {"entities": sanitized_entities})
        except Exception:
            # Fallback if APOC not available
            await self.execute_query(query_without_apoc, {"entities": sanitized_entities})
        logger.info("Created/updated %d entities in batch", len(entities))
    
    async def create_relationship(
        self,
        from_id: str,
        to_id: str,
        relationship_type: RelationshipType,
        properties: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Create a relationship between two entities.
        
        Args:
            from_id: Source entity ID
            to_id: Target entity ID
            relationship_type: Type of relationship
            properties: Optional relationship properties
        """
        props = properties or {}
        props_str = ", ".join(f"r.{k} = ${k}" for k in props.keys())
        props_str = f", {props_str}" if props_str else ""
        
        # Use MERGE to avoid duplicate relationships
        query = f"""
        MATCH (a:Entity {{id: $from_id}}), (b:Entity {{id: $to_id}})
        MERGE (a)-[r:{relationship_type.value} {props_str}]->(b)
        RETURN r
        """
        
        params = {"from_id": from_id, "to_id": to_id, **props}
        await self.execute_query(query, params)
        logger.debug("Created relationship %s between %s and %s", relationship_type.value, from_id, to_id)
    
    async def create_relationships_batch(
        self,
        relationships: List[Dict[str, Any]],
    ) -> None:
        """Create multiple relationships in a single transaction.
        
        Args:
            relationships: List of relationship dictionaries with from_id, to_id, type, and optional properties
        """
        if not relationships:
            return
        
        query = """
        UNWIND $relationships AS rel
        MATCH (a:Entity {id: rel.from_id}), (b:Entity {id: rel.to_id})
        CALL apoc.create.relationship(a, rel.type, rel.properties, b) YIELD rel as r
        RETURN count(r)
        """
        
        # Fallback to basic relationship creation if APOC is not available
        try:
            await self.execute_query(query, {"relationships": relationships})
        except Exception:
            # Fallback: create relationships one by one
            for rel in relationships:
                await self.create_relationship(
                    from_id=rel["from_id"],
                    to_id=rel["to_id"],
                    relationship_type=RelationshipType(rel["type"]),
                    properties=rel.get("properties"),
                )
        
        logger.info("Created %d relationships in batch", len(relationships))
    
    async def find_entity_by_name(
        self,
        name: str,
        entity_type: Optional[EntityType] = None,
    ) -> List[Dict[str, Any]]:
        """Find entities by name.
        
        Args:
            name: Entity name to search for
            entity_type: Optional entity type filter
            
        Returns:
            List of matching entities as dictionaries
        """
        if entity_type:
            query = """
            MATCH (e:Entity {name: $name, type: $type})
            RETURN properties(e) as e
            LIMIT 50
            """
            params = {"name": name, "type": entity_type.value}
        else:
            query = """
            MATCH (e:Entity)
            WHERE e.name = $name OR e.qualified_name CONTAINS $name
            RETURN properties(e) as e
            LIMIT 50
            """
            params = {"name": name}
        
        results = await self.execute_query(query, params)
        return [record.get("e", {}) for record in results if record.get("e")]
    
    async def find_entity_by_id(self, entity_id: str) -> Optional[Dict[str, Any]]:
        """Find entity by ID.
        
        Args:
            entity_id: Entity ID
            
        Returns:
            Entity dictionary or None if not found
        """
        query = "MATCH (e:Entity {id: $id}) RETURN properties(e) as e"
        results = await self.execute_query(query, {"id": entity_id})
        
        if results and results[0].get("e"):
            return results[0].get("e")
        return None
    
    async def get_dependencies(self, entity_id: str) -> List[Dict[str, Any]]:
        """Get entities that this entity depends on.
        
        Args:
            entity_id: Entity ID
            
        Returns:
            List of dependency entities
        """
        query = """
        MATCH (e:Entity {id: $id})-[r:DEPENDS_ON|IMPORTS|INHERITS_FROM]->(dep:Entity)
        RETURN properties(dep) as dep, type(r) as rel_type
        LIMIT 100
        """
        
        results = await self.execute_query(query, {"id": entity_id})
        return [{"entity": record.get("dep", {}), "relationship": record.get("rel_type")} for record in results if record.get("dep")]
    
    async def get_dependents(self, entity_id: str) -> List[Dict[str, Any]]:
        """Get entities that depend on this entity.
        
        Args:
            entity_id: Entity ID
            
        Returns:
            List of dependent entities
        """
        query = """
        MATCH (dep:Entity)-[r:DEPENDS_ON|IMPORTS|INHERITS_FROM]->(e:Entity {id: $id})
        RETURN properties(dep) as dep, type(r) as rel_type
        LIMIT 100
        """
        
        results = await self.execute_query(query, {"id": entity_id})
        return [{"entity": record.get("dep", {}), "relationship": record.get("rel_type")} for record in results if record.get("dep")]
    
    async def get_graph_statistics(self) -> Dict[str, Any]:
        """Get knowledge graph statistics.
        
        Returns:
            Dictionary with graph statistics
        """
        queries = {
            "total_entities": "MATCH (e:Entity) RETURN count(e) as count",
            "total_relationships": "MATCH ()-[r]->() RETURN count(r) as count",
            "entities_by_type": """
                MATCH (e:Entity)
                RETURN e.type as type, count(e) as count
                ORDER BY count DESC
            """,
            "relationships_by_type": """
                MATCH ()-[r]->()
                RETURN type(r) as type, count(r) as count
                ORDER BY count DESC
            """,
        }
        
        stats: Dict[str, Any] = {}
        
        for key, query in queries.items():
            try:
                results = await self.execute_query(query)
                if key in ["total_entities", "total_relationships"]:
                    stats[key] = results[0].get("count", 0) if results else 0
                else:
                    stats[key] = [dict(record) for record in results]
            except Exception as e:
                logger.warning("Failed to get statistic %s: %s", key, e)
                stats[key] = [] if "by_type" in key else 0
        
        return stats
