import time
from flask import Blueprint, request, jsonify
from website.db import get_db_connection
from website.utils import token_required
from website.celery_app import celery


from datetime import datetime

tasks_bp = Blueprint('tasks', __name__)


def handle_db():
    conn = get_db_connection()
    cur = conn.cursor()
    return conn, cur


def close_db(conn, cur):
    if cur:
        cur.close()
    if conn:
        conn.close()


# 1. POST /projects/<project_id>/tasks — Create Task
@tasks_bp.route('/projects/<int:project_id>/tasks', methods=['POST'])
@token_required
def create_task(user_id, project_id):
    conn = None
    cur = None
    try:
        data = request.get_json()

        if not data or 'title' not in data:
            return jsonify({'error': 'Title is required'}), 400

        title = data['title']
        status = data.get('status', 'pending')
        due_date = data.get('due_date')

        # Validate date (if provided)
        if due_date:
            try:
                datetime.strptime(due_date, "%Y-%m-%d")
            except ValueError:
                return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400

        conn, cur = handle_db()

        # Check if project belongs to the user
        cur.execute("SELECT id FROM projects WHERE id = %s AND user_id = %s AND is_deleted = FALSE",
                    (project_id, user_id))
        project = cur.fetchone()

        if not project:
            return jsonify({'error': 'Project not found or unauthorized'}), 404

        # Insert task
        cur.execute(
            """INSERT INTO tasks (project_id, user_id, title, status, due_date) 
               VALUES (%s, %s, %s, %s, %s)
               RETURNING id, title, status, due_date, created_at""",
            (project_id, user_id, title, status, due_date)
        )

        new_task = cur.fetchone()
        conn.commit()

        return jsonify({
            'message': 'Task created',
            'task': dict(new_task)
        }), 201

    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': str(e)}), 500

    finally:
        close_db(conn, cur)


# 2. GET /projects/<project_id>/tasks — List Tasks With Filters
@tasks_bp.route('/projects/<int:project_id>/tasks', methods=['GET'])
@token_required
def get_tasks(user_id, project_id):
    conn = None
    cur = None
    try:
        status = request.args.get('status')          # optional
        due_date = request.args.get('due_date')      # optional

        conn, cur = handle_db()

        # Check project exists & belongs to user
        cur.execute("SELECT id FROM projects WHERE id = %s AND user_id = %s AND is_deleted = FALSE",
                    (project_id, user_id))
        project = cur.fetchone()

        if not project:
            return jsonify({'error': 'Project not found or unauthorized'}), 404

        # Build dynamic query
        query = """
            SELECT id, title, status, due_date, created_at
            FROM tasks
            WHERE project_id = %s AND user_id = %s AND is_deleted = FALSE
        """

        params = [project_id, user_id]

        if status:
            query += " AND status = %s"
            params.append(status)

        if due_date:
            query += " AND due_date = %s"
            params.append(due_date)

        query += " ORDER BY created_at DESC"

        cur.execute(query, params)
        tasks = cur.fetchall()

        tasks_list = [dict(task) for task in tasks]

        return jsonify({
            'tasks': tasks_list,
            'count': len(tasks_list)
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

    finally:
        close_db(conn, cur)


# 3. PUT /tasks/<task_id> — Update Task
@tasks_bp.route('/tasks/<int:task_id>', methods=['PUT'])
@token_required
def update_task(user_id, task_id):
    conn = None
    cur = None
    try:
        data = request.get_json()

        if not data:
            return jsonify({'error': 'No data provided'}), 400

        fields = []
        values = []

        if 'title' in data:
            fields.append("title = %s")
            values.append(data['title'])

        if 'status' in data:
            fields.append("status = %s")
            values.append(data['status'])

        if 'due_date' in data:
            try:
                datetime.strptime(data['due_date'], "%Y-%m-%d")
            except ValueError:
                return jsonify({'error': 'Invalid date format (YYYY-MM-DD required)'}), 400

            fields.append("due_date = %s")
            values.append(data['due_date'])

        if not fields:
            return jsonify({'error': 'No valid fields to update'}), 400

        values.extend([task_id, user_id])

        conn, cur = handle_db()

        query = f"""
            UPDATE tasks
            SET {', '.join(fields)}
            WHERE id = %s AND user_id = %s AND is_deleted = FALSE
            RETURNING id, title, status, due_date, created_at
        """

        cur.execute(query, values)
        updated = cur.fetchone()

        if not updated:
            return jsonify({'error': 'Task not found or unauthorized'}), 404

        conn.commit()

        return jsonify({
            'message': 'Task updated successfully',
            'task': dict(updated)
        }), 200

    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': str(e)}), 500

    finally:
        close_db(conn, cur)


# 4. DELETE /tasks/<task_id> — Soft Delete
@tasks_bp.route('/tasks/<task_id>', methods=['DELETE'])
@token_required
def delete_task(user_id, task_id):
    conn = None
    cur = None
    try:
        conn, cur = handle_db()

        cur.execute(
            """
            UPDATE tasks SET is_deleted = TRUE
            WHERE id = %s AND user_id = %s AND is_deleted = FALSE
            RETURNING id, title
            """,
            (task_id, user_id)
        )

        deleted = cur.fetchone()

        if not deleted:
            return jsonify({'error': 'Task not found or unauthorized'}), 404

        conn.commit()

        return jsonify({
            'message': 'Task deleted successfully',
            'deleted_task': dict(deleted)
        }), 200

    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({'error': str(e)}), 500

    finally:
        close_db(conn, cur)



@tasks_bp.route('/projects/<int:project_id>/tasks', methods=['GET'])
@token_required
def get_project_tasks(user_id, project_id):
    conn = None
    cur = None
    try:
        # --- SIMPLE PAGINATION ---
        page = int(request.args.get("page", 1))     # default 1
        limit = int(request.args.get("limit", 10))  # default 10
        offset = (page - 1) * limit                 # skip items

        conn, cur = handle_db()

        # Verify project belongs to user
        cur.execute("""
            SELECT id FROM projects
            WHERE id = %s AND user_id = %s AND is_deleted = FALSE
        """, (project_id, user_id))

        project = cur.fetchone()
        if not project:
            return jsonify({'error': 'Project not found'}), 404

        # --- MAIN PAGINATED QUERY ---
        cur.execute("""
            SELECT id, title, status, due_date, created_at
            FROM tasks
            WHERE project_id = %s AND is_deleted = FALSE
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """, (project_id, limit, offset))

        tasks = cur.fetchall()
        tasks_list = [dict(task) for task in tasks]

        return jsonify({
            "page": page,
            "limit": limit,
            "tasks": tasks_list,
            "count": len(tasks_list)
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500

    finally:
        close_db(conn, cur)


@celery.task  # ✅ important decorator
def send_welcome_email(user_email):
    print(f"Preparing welcome email for: {user_email}")
    time.sleep(2)
    print(f"Welcome email sent to: {user_email}")
    return "Email sent"