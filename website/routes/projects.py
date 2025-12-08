from flask import Blueprint, request, jsonify
from website.db import get_db_connection
from website.utils import token_required
import psycopg2

projects_bp = Blueprint('projects', __name__)


def handle_database_connection():
    """Helper function to handle database connection and cursor"""
    conn = get_db_connection()
    cur = conn.cursor()
    return conn, cur


def close_database_connection(conn, cur):
    """Helper function to safely close database connection"""
    if cur:
        cur.close()
    if conn:
        conn.close()


# POST /projects - Create new project
@projects_bp.route('/projects', methods=['POST'])
@token_required
def create_project(user_id):
    """
    Create a new project for the authenticated user
    Required: name
    Optional: description
    """
    # Initialize variables to avoid reference errors
    conn = None
    cur = None

    try:
        # Get request data
        data = request.get_json()

        # Validate required fields
        if not data or not data.get('name'):
            return jsonify({'error': 'Project name is required'}), 400

        name = data.get('name')
        description = data.get('description', '')  # Optional field

        # Database operations
        conn, cur = handle_database_connection()

        # Insert new project
        cur.execute(
            "INSERT INTO projects (name, description, user_id) VALUES (%s, %s, %s) RETURNING id, name, description, created_at",
            (name, description, user_id)
        )

        new_project = cur.fetchone()
        conn.commit()

        return jsonify({
            'message': 'Project created successfully',
            'project': dict(new_project)
        }), 201

    except psycopg2.IntegrityError:
        if conn:
            conn.rollback()
        return jsonify({'error': 'Database integrity error - possible duplicate'}), 400

    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': f'Server error: {str(e)}'}), 500

    finally:
        close_database_connection(conn, cur)


# GET /projects - Get all user's projects
@projects_bp.route('/projects', methods=['GET'])
@token_required
def get_projects(user_id):
    """
    Get all projects for the authenticated user
    Excludes soft-deleted projects
    """
    # Initialize variables to avoid reference errors
    conn = None
    cur = None

    try:
        conn, cur = handle_database_connection()

        # Get user's projects
        cur.execute(
            """SELECT id, name, description, created_at 
            FROM projects 
            WHERE user_id = %s AND is_deleted = FALSE 
            ORDER BY created_at DESC""",
            (user_id,)
        )

        projects = cur.fetchall()

        # Convert to list of dictionaries
        projects_list = [dict(project) for project in projects]

        return jsonify({
            'projects': projects_list,
            'count': len(projects_list)
        }), 200

    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

    finally:
        close_database_connection(conn, cur)


# GET /projects/<id> - Get single project
@projects_bp.route('/projects/<int:project_id>', methods=['GET'])
@token_required
def get_project(user_id, project_id):
    """
    Get a single project by ID
    User can only access their own projects
    """
    # Initialize variables to avoid reference errors
    conn = None
    cur = None

    try:
        conn, cur = handle_database_connection()

        cur.execute(
            """SELECT id, name, description, created_at 
            FROM projects 
            WHERE id = %s AND user_id = %s AND is_deleted = FALSE""",
            (project_id, user_id)
        )

        project = cur.fetchone()

        if not project:
            return jsonify({'error': 'Project not found'}), 404

        return jsonify({
            'project': dict(project)
        }), 200

    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

    finally:
        close_database_connection(conn, cur)


# PUT /projects/<id> - Update project
@projects_bp.route('/projects/<int:project_id>', methods=['PUT'])
@token_required
def update_project(user_id, project_id):
    """
    Update a project - only the owner can update
    Can update: name and/or description
    """
    # Initialize variables to avoid reference errors
    conn = None
    cur = None

    try:
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        # Check which fields to update
        update_fields = []
        values = []

        if 'name' in data and data['name']:
            update_fields.append("name = %s")
            values.append(data['name'])

        if 'description' in data:
            update_fields.append("description = %s")
            values.append(data['description'])

        if not update_fields:
            return jsonify({'error': 'No valid fields to update'}), 400

        # Add WHERE clause parameters
        values.extend([project_id, user_id])

        conn, cur = handle_database_connection()

        # Build and execute update query
        query = f"""
            UPDATE projects 
            SET {', '.join(update_fields)} 
            WHERE id = %s AND user_id = %s AND is_deleted = FALSE
            RETURNING id, name, description, created_at
        """

        cur.execute(query, values)
        updated_project = cur.fetchone()

        if not updated_project:
            if conn:
                conn.rollback()
            return jsonify({'error': 'Project not found or access denied'}), 404

        conn.commit()

        return jsonify({
            'message': 'Project updated successfully',
            'project': dict(updated_project)
        }), 200

    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': f'Server error: {str(e)}'}), 500

    finally:
        close_database_connection(conn, cur)


# DELETE /projects/<id> - Soft delete project
@projects_bp.route('/projects/<int:project_id>', methods=['DELETE'])
@token_required
def delete_project(user_id, project_id):
    """
    Soft delete a project (sets is_deleted = TRUE)
    Only the owner can delete their projects
    """
    # Initialize variables to avoid reference errors
    conn = None
    cur = None

    try:
        conn, cur = handle_database_connection()

        # Soft delete by setting is_deleted flag
        cur.execute(
            """
            UPDATE projects 
            SET is_deleted = TRUE
            WHERE id = %s AND user_id = %s AND is_deleted = FALSE
            RETURNING id, name
            """,
            (project_id, user_id)
        )

        deleted_project = cur.fetchone()

        if not deleted_project:
            if conn:
                conn.rollback()
            return jsonify({'error': 'Project not found or access denied'}), 404

        conn.commit()

        return jsonify({
            'message': 'Project deleted successfully',
            'deleted_project': dict(deleted_project)
        }), 200

    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': f'Server error: {str(e)}'}), 500

    finally:
        close_database_connection(conn, cur)


