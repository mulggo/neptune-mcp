"""
멀티 에이전트 관리자
새로운 에이전트 추가 시 설정 파일만 수정하면 되는 확장 가능한 구조
"""
import yaml
import importlib
from typing import Dict, List, Optional, Any, AsyncGenerator
from dataclasses import dataclass
from pathlib import Path

class AgentConfig:
    """에이전트 설정 데이터 클래스 - 동적 필드 지원"""
    
    def __init__(self, name: str, **kwargs):
        # 필수 필드
        self.name = name
        
        # 기본 필드들
        self.display_name = kwargs.get('display_name', name)
        self.description = kwargs.get('description', '')
        self.module_path = kwargs.get('module_path', '')
        self.bedrock_agent_id = kwargs.get('bedrock_agent_id', '')
        self.bedrock_alias_id = kwargs.get('bedrock_alias_id', '')
        self.knowledge_base_id = kwargs.get('knowledge_base_id', '')
        self.lambda_function_name = kwargs.get('lambda_function_name')
        self.ui_config = kwargs.get('ui_config')
        self.enabled = kwargs.get('enabled', True)
        self.bedrock_model_id = kwargs.get('bedrock_model_id')
        self.lambda_function_names = kwargs.get('lambda_function_names')
        self.reranker_model_arn = kwargs.get('reranker_model_arn')
        
        # 스트리밍 관련 필드
        self.streaming_enabled = kwargs.get('streaming_enabled')
        self.streaming_config = kwargs.get('streaming_config')
        
        # 추가 필드들을 _extra에 저장
        known_fields = {
            'display_name', 'description', 'module_path', 'bedrock_agent_id',
            'bedrock_alias_id', 'knowledge_base_id', 'lambda_function_name',
            'ui_config', 'enabled', 'bedrock_model_id', 'lambda_function_names',
            'reranker_model_arn', 'streaming_enabled', 'streaming_config'
        }
        self._extra = {k: v for k, v in kwargs.items() if k not in known_fields}

class AgentManager:
    """에이전트 관리자 - 모든 에이전트의 등록, 관리, 라우팅 담당"""
    
    def __init__(self, config_path: str = "config/agents.yaml", debug: bool = True):
        self.config_path = config_path
        self.debug = debug
        self.agents: Dict[str, AgentConfig] = {}
        self.agent_instances: Dict[str, Any] = {}
        self.load_agents()
    
    def load_agents(self):
        """설정 파일에서 에이전트 정보 로드"""
        import os
        from dotenv import load_dotenv
        
        # 환경변수 로드
        load_dotenv()
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            for agent_name, agent_config in config.get('agents', {}).items():
                # lambda_function_names에서 환경변수 치환
                if 'lambda_function_names' in agent_config:
                    lambda_names = agent_config['lambda_function_names']
                    if isinstance(lambda_names, dict):
                        for key, value in lambda_names.items():
                            if isinstance(value, str) and value.startswith('${') and value.endswith('}'):
                                env_var = value[2:-1]  # ${ 와 } 제거
                                lambda_names[key] = os.getenv(env_var, '')
                
                self.agents[agent_name] = AgentConfig(
                    name=agent_name,
                    **agent_config
                )
                
                # 에이전트가 활성화되어 있으면 인스턴스 생성
                if agent_config.get('enabled', True):
                    self._load_agent_instance(agent_name)
                    
        except FileNotFoundError:
            if self.debug:
                print(f"[DEBUG] 설정 파일을 찾을 수 없습니다: {self.config_path}")
        except Exception as e:
            if self.debug:
                print(f"[DEBUG] 에이전트 로드 중 오류: {e}")
    
    def _load_agent_instance(self, agent_name: str):
        """에이전트 인스턴스 동적 로딩"""
        try:
            agent_config = self.agents[agent_name]
            module = importlib.import_module(agent_config.module_path)
            
            # Plan-Execute Agent는 스트리밍 버전 우선 사용
            if agent_name == 'plan_execute':
                try:
                    # 새로운 스트리밍 버전 시도
                    streaming_module = importlib.import_module('agents.plan_execute_agent.streaming_agent_v2')
                    agent_class = getattr(streaming_module, 'StreamingPlanExecuteAgent')
                except (ImportError, Exception) as e:
                    # 폴백: 기존 버전 (strands 에러 포함)
                    if self.debug:
                        print(f"[DEBUG] 스트리밍 버전 로드 실패, 기존 버전 사용: {e}")
                    agent_class = getattr(module, 'PlanExecuteAgent')
            else:
                agent_class = getattr(module, 'Agent')
            
            self.agent_instances[agent_name] = agent_class(agent_config)
            
        except Exception as e:
            if self.debug:
                print(f"[DEBUG] 에이전트 {agent_name} 로드 실패: {e}")
                import traceback
                traceback.print_exc()
    
    def get_available_agents(self) -> List[AgentConfig]:
        """사용 가능한 에이전트 목록 반환"""
        return [config for config in self.agents.values() if config.enabled]
    
    def get_agent(self, agent_name: str) -> Optional[Any]:
        """특정 에이전트 인스턴스 반환"""
        return self.agent_instances.get(agent_name)
    
    def route_message(self, agent_name: str, message: str, session_id: str, kb_id: str = None) -> Dict:
        """메시지를 해당 에이전트로 라우팅"""
        agent = self.get_agent(agent_name)
        if not agent:
            return {
                "error": f"에이전트 '{agent_name}'를 찾을 수 없습니다.",
                "success": False
            }
        
        try:
            # Plan-Execute Agent인 경우 KB ID 설정
            if agent_name == 'plan_execute' and kb_id:
                agent.kb_id = kb_id
            
            return agent.process_message(message, session_id)
        except Exception as e:
            return {
                "error": f"에이전트 처리 중 오류: {str(e)}",
                "success": False
            }
    
    async def route_message_stream(self, agent_name: str, message: str, session_id: str, kb_id: str = None):
        """메시지를 해당 에이전트로 스트리밍 라우팅"""
        agent = self.get_agent(agent_name)
        if not agent:
            yield f"에러: 에이전트 '{agent_name}'를 찾을 수 없습니다."
            return
        
        try:
            # Plan-Execute Agent인 경우 KB ID 설정
            if agent_name == 'plan_execute' and kb_id:
                agent.kb_id = kb_id
            
            # 스트리밍 지원 확인
            if hasattr(agent, 'process_message_stream'):
                async for chunk in agent.process_message_stream(message, session_id):
                    yield chunk
            else:
                # 폴백: 기존 동기 방식
                result = agent.process_message(message, session_id)
                yield result.get('content', '스트리밍을 지원하지 않는 에이전트입니다.')
                
        except Exception as e:
            yield f"에러: {str(e)}"
    
    def add_agent(self, agent_config: AgentConfig):
        """런타임에 새 에이전트 추가"""
        self.agents[agent_config.name] = agent_config
        if agent_config.enabled:
            self._load_agent_instance(agent_config.name)
    
    def reload_agents(self):
        """에이전트 설정 다시 로드"""
        self.agents.clear()
        self.agent_instances.clear()
        self.load_agents()