"""Repository parsing and AST extraction."""

import ast
import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiofiles
from git import Repo

from shared.exceptions import ParsingError, RepositoryCloneError
from shared.models import CodeEntity, EntityType, RelationshipType

logger = logging.getLogger(__name__)


class RepositoryParser:
    """Parser for Python repositories."""
    
    def __init__(self, cache_dir: str = "/tmp/repos") -> None:
        """Initialize the repository parser.
        
        Args:
            cache_dir: Directory to cache cloned repositories
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    async def clone_repository(self, repository_url: str) -> Path:
        """Clone a Git repository.
        
        Args:
            repository_url: URL of repository to clone
            
        Returns:
            Path to cloned repository
            
        Raises:
            RepositoryCloneError: If cloning fails
        """
        try:
            # Create unique directory name from URL
            url_hash = hashlib.md5(repository_url.encode()).hexdigest()[:8]
            repo_name = repository_url.split("/")[-1].replace(".git", "")
            repo_path = self.cache_dir / f"{repo_name}_{url_hash}"
            
            # Clone if doesn't exist, otherwise pull
            if repo_path.exists():
                logger.info("Repository already exists, pulling latest")
                repo = Repo(repo_path)
                repo.remotes.origin.pull()
            else:
                logger.info("Cloning repository from %s", repository_url)
                Repo.clone_from(repository_url, repo_path)
            
            return repo_path
        
        except Exception as e:
            logger.error("Failed to clone repository: %s", e)
            raise RepositoryCloneError(f"Repository cloning failed: {e}")
    
    async def find_python_files(self, repo_path: Path) -> List[Path]:
        """Find all Python files in repository.
        
        Args:
            repo_path: Path to repository
            
        Returns:
            List of Python file paths
        """
        python_files = []
        
        for root, dirs, files in os.walk(repo_path):
            # Skip common non-source directories
            dirs[:] = [
                d for d in dirs
                if d not in {".git", "__pycache__", ".venv", "venv", "node_modules"}
            ]
            
            for file in files:
                if file.endswith(".py"):
                    python_files.append(Path(root) / file)
        
        logger.info("Found %d Python files", len(python_files))
        return python_files
    
    async def parse_file(self, file_path: Path) -> Dict[str, Any]:
        """Parse a Python file and extract AST.
        
        Args:
            file_path: Path to Python file
            
        Returns:
            Dictionary with AST and metadata
            
        Raises:
            ParsingError: If parsing fails
        """
        try:
            async with aiofiles.open(file_path, "r", encoding="utf-8") as f:
                source_code = await f.read()
            
            # Parse AST
            tree = ast.parse(source_code, filename=str(file_path))
            
            return {
                "file_path": str(file_path),
                "source_code": source_code,
                "ast": tree,
                "lines": source_code.count("\n") + 1,
            }
        
        except SyntaxError as e:
            logger.error("Syntax error in %s: %s", file_path, e)
            raise ParsingError(str(file_path), f"Syntax error: {e}")
        except Exception as e:
            logger.error("Failed to parse %s: %s", file_path, e)
            raise ParsingError(str(file_path), f"Parsing failed: {e}")
    
    async def extract_entities(
        self,
        ast_data: Dict[str, Any],
        file_path: str,
    ) -> List[CodeEntity]:
        """Extract code entities from AST.
        
        Args:
            ast_data: AST data from parse_file
            file_path: Path to source file
            
        Returns:
            List of extracted entities
        """
        tree = ast_data["ast"]
        entities = []
        
        # Extract module-level entities
        module_id = self._generate_id(file_path)
        module_name = Path(file_path).stem
        
        entities.append(
            CodeEntity(
                id=module_id,
                type=EntityType.MODULE,
                name=module_name,
                qualified_name=module_name,
                file_path=file_path,
                line_start=1,
                line_end=ast_data["lines"],
                docstring=ast.get_docstring(tree),
            )
        )
        
        # Walk the AST and extract entities
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                entities.extend(self._extract_class(node, file_path, module_name))
            elif isinstance(node, ast.FunctionDef):
                # Only top-level functions (not methods)
                if not any(isinstance(p, ast.ClassDef) for p in ast.walk(tree)):
                    entities.append(self._extract_function(node, file_path, module_name))
        
        return entities
    
    def _extract_class(
        self,
        node: ast.ClassDef,
        file_path: str,
        module_name: str,
    ) -> List[CodeEntity]:
        """Extract class and its methods.
        
        Args:
            node: AST ClassDef node
            file_path: Source file path
            module_name: Module name
            
        Returns:
            List of entities (class and methods)
        """
        entities = []
        
        qualified_name = f"{module_name}.{node.name}"
        class_id = self._generate_id(qualified_name)
        
        # Extract class
        entities.append(
            CodeEntity(
                id=class_id,
                type=EntityType.CLASS,
                name=node.name,
                qualified_name=qualified_name,
                file_path=file_path,
                line_start=node.lineno,
                line_end=node.end_lineno or node.lineno,
                docstring=ast.get_docstring(node),
                metadata={
                    "bases": [self._get_name(base) for base in node.bases],
                    "decorators": [self._get_name(dec) for dec in node.decorator_list],
                },
            )
        )
        
        # Extract methods
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                method = self._extract_method(item, file_path, qualified_name)
                entities.append(method)
        
        return entities
    
    def _extract_function(
        self,
        node: ast.FunctionDef,
        file_path: str,
        module_name: str,
    ) -> CodeEntity:
        """Extract function entity.
        
        Args:
            node: AST FunctionDef node
            file_path: Source file path
            module_name: Module name
            
        Returns:
            Function entity
        """
        qualified_name = f"{module_name}.{node.name}"
        function_id = self._generate_id(qualified_name)
        
        return CodeEntity(
            id=function_id,
            type=EntityType.FUNCTION,
            name=node.name,
            qualified_name=qualified_name,
            file_path=file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            docstring=ast.get_docstring(node),
            metadata={
                "parameters": [arg.arg for arg in node.args.args],
                "decorators": [self._get_name(dec) for dec in node.decorator_list],
                "returns": self._get_annotation(node.returns),
            },
        )
    
    def _extract_method(
        self,
        node: ast.FunctionDef,
        file_path: str,
        class_qualified_name: str,
    ) -> CodeEntity:
        """Extract method entity.
        
        Args:
            node: AST FunctionDef node
            file_path: Source file path
            class_qualified_name: Qualified name of parent class
            
        Returns:
            Method entity
        """
        qualified_name = f"{class_qualified_name}.{node.name}"
        method_id = self._generate_id(qualified_name)
        
        # Determine method type
        is_classmethod = any(
            self._get_name(dec) == "classmethod" for dec in node.decorator_list
        )
        is_staticmethod = any(
            self._get_name(dec) == "staticmethod" for dec in node.decorator_list
        )
        
        return CodeEntity(
            id=method_id,
            type=EntityType.METHOD,
            name=node.name,
            qualified_name=qualified_name,
            file_path=file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            docstring=ast.get_docstring(node),
            metadata={
                "parameters": [arg.arg for arg in node.args.args],
                "decorators": [self._get_name(dec) for dec in node.decorator_list],
                "returns": self._get_annotation(node.returns),
                "is_classmethod": is_classmethod,
                "is_staticmethod": is_staticmethod,
            },
        )
    
    async def extract_relationships(
        self,
        ast_data: Dict[str, Any],
        entities: List[CodeEntity],
    ) -> List[Dict[str, Any]]:
        """Extract relationships between entities.
        
        Args:
            ast_data: AST data
            entities: List of entities from extract_entities
            
        Returns:
            List of relationships
        """
        relationships = []
        tree = ast_data["ast"]
        
        # Build entity lookup
        entity_by_qualified_name = {e.qualified_name: e for e in entities}
        
        # Module contains classes and functions
        module_entity = next((e for e in entities if e.type == EntityType.MODULE), None)
        if module_entity:
            for entity in entities:
                if entity.type in {EntityType.CLASS, EntityType.FUNCTION}:
                    relationships.append({
                        "from_id": module_entity.id,
                        "to_id": entity.id,
                        "type": RelationshipType.CONTAINS,
                    })
        
        # Class contains methods
        for entity in entities:
            if entity.type == EntityType.CLASS:
                for method in entities:
                    if (
                        method.type == EntityType.METHOD
                        and method.qualified_name.startswith(entity.qualified_name + ".")
                    ):
                        relationships.append({
                            "from_id": entity.id,
                            "to_id": method.id,
                            "type": RelationshipType.CONTAINS,
                        })
        
        # Extract imports
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    # Create import relationships if imported module exists
                    pass
            elif isinstance(node, ast.ImportFrom):
                # Handle from X import Y
                pass
        
        # Extract inheritance
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                qualified_name = f"{module_entity.name}.{node.name}" if module_entity else node.name
                class_entity = entity_by_qualified_name.get(qualified_name)
                
                if class_entity:
                    for base in node.bases:
                        base_name = self._get_name(base)
                        # Try to find base class entity
                        for entity in entities:
                            if entity.name == base_name and entity.type == EntityType.CLASS:
                                relationships.append({
                                    "from_id": class_entity.id,
                                    "to_id": entity.id,
                                    "type": RelationshipType.INHERITS_FROM,
                                })
        
        return relationships
    
    def _generate_id(self, qualified_name: str) -> str:
        """Generate unique ID for an entity.
        
        Args:
            qualified_name: Qualified name of entity
            
        Returns:
            Unique identifier
        """
        return hashlib.md5(qualified_name.encode()).hexdigest()
    
    def _get_name(self, node: ast.expr) -> str:
        """Get name from AST node.
        
        Args:
            node: AST expression node
            
        Returns:
            String representation of name
        """
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        elif isinstance(node, ast.Call):
            return self._get_name(node.func)
        return str(node)
    
    def _get_annotation(self, node: Optional[ast.expr]) -> Optional[str]:
        """Get string representation of type annotation.
        
        Args:
            node: AST annotation node
            
        Returns:
            String representation or None
        """
        if node is None:
            return None
        return ast.unparse(node)